# gen_app — Application Factory Specification

**Complete Design for Connected Desktop Applications**

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [The gen_app Pipeline](#2-the-gen_app-pipeline)
3. [YAML Schema — Application Definition](#3-yaml-schema--application-definition)
4. [Component Library](#4-component-library)
5. [gen_container Data Layer](#5-gen_container-data-layer)
6. [AI Assistant Integration](#6-ai-assistant-integration)
7. [Binary Stream Output](#7-binary-stream-output)
8. [Application Templates](#8-application-templates)
9. [gen_app.py Generator](#9-gen_appy-generator)
10. [Complete Examples](#10-complete-examples)

---

## 1. Architecture Overview

### The Core Idea

Every application is a **composition of components** described in YAML. gen_app reads the composition, generates C++ source via gen_data_component, wires data through gen_container, attaches an AI assistant, and emits three output forms:

```
                    ┌─────────────────────────────────────┐
                    │         application.yaml             │
                    │   (orchestrator definition)          │
                    └──────────────┬──────────────────────┘
                                   │
                    ┌──────────────▼──────────────────────┐
                    │           gen_app.py                  │
                    │   resolve → compose → emit → build   │
                    └──┬─────────┬─────────┬──────────────┘
                       │         │         │
              ┌────────▼──┐ ┌───▼────┐ ┌──▼──────────┐
              │ glob      │ │ cppux  │ │ binary      │
              │ component │ │ plugin │ │ stream      │
              │ (.so)     │ │ (.so)  │ │ (widget)    │
              └───────────┘ └────────┘ └─────────────┘
```

### Output Forms

| Form | What It Is | Use Case |
|------|-----------|----------|
| **glob_component** | Standalone shared library loadable by any host | Embedded in another application |
| **cppux_plugin** | cppux ABI plugin with describe.json | Loaded by cppux desktop runtime |
| **binary_stream** | Server that renders widget trees over CPPUX protocol | Desktop widget, remote display |

### Component Model

Components are the building blocks. Each component is:
- Defined in its own YAML file
- Has a typed configuration schema
- Declares what data it reads/writes
- Declares its UI surface (toolbar items, panels, menus)
- Can be composed into any application

```
┌─────────────────────────────────────────────────────────┐
│                    Application Shell                      │
│  ┌───────────────────────────────────────────────────┐  │
│  │ Toolbar                                           │  │
│  ├──────┬────────────────────────────────┬───────────┤  │
│  │      │                                │           │  │
│  │ Side │      Main Content Area         │  AI       │  │
│  │ bar  │                                │  Panel    │  │
│  │      │  ┌──────────────────────────┐  │           │  │
│  │ Nav  │  │  Editor / View / Canvas  │  │ Assistant │  │
│  │ Tree │  │                          │  │ Chat      │  │
│  │      │  │                          │  │ Actions   │  │
│  │      │  └──────────────────────────┘  │           │  │
│  │      │                                │           │  │
│  ├──────┴────────────────────────────────┴───────────┤  │
│  │ Status Bar                                        │  │
│  └───────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

---

## 2. The gen_app Pipeline

### Stage Graph

| Stage | Function | Produces |
|-------|----------|----------|
| `resolve` | Load YAML, merge profiles, validate | Effective definition |
| `compose` | Resolve component references, merge UI | Composed component tree |
| `data` | Generate gen_container schema, storage config | Database schema + connection defs |
| `ui` | Generate cppux widget tree from components | Widget hierarchy |
| `ai` | Wire AI assistant panel and actions | AI integration code |
| `stream` | Generate binary stream server config | Stream endpoint definitions |
| `emit` | Invoke gen_data_component for each component | C++ source files |
| `build` | Compile via gen_data_component | .so / .dll / .dylib |
| `package` | Bundle all outputs | glob + plugin + stream package |

### Tool Chain

```
gen_app.py
  ├── gen_data_component.py   (C++ code generation + compilation)
  ├── gen_container            (database facade: mapdb, universal_db)
  ├── gcgen.py                 (cipher components for sealed storage)
  ├── gen_webserver.py         (binary stream server)
  └── cppux                    (UI runtime)
```

---

## 3. YAML Schema — Application Definition

### Top-Level Structure

```yaml
# =============================================================================
# application.yaml — gen_app application definition
# =============================================================================
apiVersion: genapp/v1
kind: application

metadata:
  name: word_processor           # Application identifier
  version: 1.0.0
  category: office               # office | media | productivity | utility | community
  description: |
    Full-featured word processor with AI assistance,
    cloud storage, and collaborative editing.
  icon: assets/word_icon.png
  author: Anthony Matarazzo
  license: MIT

# ---------------------------------------------------------------------------
# Window and theme
# ---------------------------------------------------------------------------
window:
  title: "LOWL Writer"
  width: 1280
  height: 800
  min_width: 800
  min_height: 600
  resizable: true
  theme: modern                  # modern | classic | minimal | dark
  accent_color: "#4A90D9"
  font_family: "Inter"
  font_size: 14

# ---------------------------------------------------------------------------
# Layout: the application shell
# ---------------------------------------------------------------------------
layout:
  toolbar:
    position: top
    style: ribbon                # ribbon | classic | minimal
    groups:
      - name: file
        items: [new, open, save, save_as, export, print]
      - name: edit
        items: [undo, redo, cut, copy, paste, find, replace]
      - name: view
        items: [zoom_in, zoom_out, fullscreen, sidebar_toggle, ai_toggle]
      - name: insert
        items: [image, table, chart, link, comment]
      - name: format
        items: [bold, italic, underline, font_family, font_size,
                align_left, align_center, align_right, align_justify]
      - name: ai
        items: [ai_assist, ai_summarize, ai_rewrite, ai_translate]

  sidebar:
    position: left
    width: 260
    collapsible: true
    default_collapsed: false
    sections:
      - name: navigation
        widget: tree_view
        binds_to: project.structure
      - name: pages
        widget: list_view
        binds_to: document.pages
      - name: bookmarks
        widget: list_view
        binds_to: document.bookmarks

  statusbar:
    enabled: true
    items:
      - { type: label, binds_to: document.word_count, format: "{value} words" }
      - { type: label, binds_to: document.page_count, format: "Page {value}" }
      - { type: separator }
      - { type: label, binds_to: storage.sync_status }
      - { type: progress, binds_to: ai.processing, width: 120 }

  panels:
    - name: ai_panel
      position: right
      width: 320
      collapsible: true
      default_visible: false
      component: ai_assistant

# ---------------------------------------------------------------------------
# Components: the functional blocks
# ---------------------------------------------------------------------------
components:
  - ref: text_editor
    slot: main
    config:
      mode: rich_text
      spell_check: true
      word_wrap: true
      auto_save: true
      auto_save_interval: 30s

  - ref: chart_view
    slot: dialog
    config:
      chart_types: [bar, line, pie, scatter]
      data_source: document.tables

  - ref: presentation_view
    slot: dialog
    config:
      slide_size: 16:9
      transitions: true

  - ref: file_explorer
    slot: sidebar_section
    config:
      root: project.files
      show_hidden: false

  - ref: ai_assistant
    slot: panel
    config:
      model: default
      context_window: 8192
      tools: [summarize, rewrite, translate, outline, research]

  - ref: graph_renderer
    slot: embedded
    config:
      engine: cairo
      antialias: true
      dpi: 144

# ---------------------------------------------------------------------------
# Data model: gen_container backed
# ---------------------------------------------------------------------------
data:
  storage: gen_container
  backend: mapdb                 # mapdb | sqlite | postgresql | memory
  path: /var/lib/lowl/projects/
  cloud_sync:
    enabled: true
    provider: s3                 # s3 | gcs | azure | webdav
    endpoint: vault://cloud/storage_endpoint
    bucket: lowl-documents
    sync_mode: bidirectional     # bidirectional | upload_only | download_only
    conflict_resolution: ask_user

  schema:
    tables:
      documents:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: title, type: text }
          - { name: content, type: blob }
          - { name: content_format, type: text, default: "lowl_doc" }
          - { name: created_at, type: datetime }
          - { name: modified_at, type: datetime }
          - { name: version, type: integer }
          - { name: parent_id, type: uuid, nullable: true }
        indexes:
          - { name: by_title, columns: [title] }
          - { name: by_modified, columns: [modified_at] }

      pages:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: document_id, type: uuid, foreign_key: documents.id }
          - { name: page_number, type: integer }
          - { name: content, type: blob }
          - { name: layout, type: json }

      revisions:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: document_id, type: uuid, foreign_key: documents.id }
          - { name: version, type: integer }
          - { name: content, type: blob }
          - { name: created_at, type: datetime }
          - { name: author, type: text }
          - { name: change_summary, type: text }

      bookmarks:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: document_id, type: uuid, foreign_key: documents.id }
          - { name: label, type: text }
          - { name: position, type: json }

      assets:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: document_id, type: uuid, foreign_key: documents.id }
          - { name: asset_type, type: text }  # image, audio, video, font
          - { name: data, type: blob }
          - { name: mime_type, type: text }
          - { name: thumbnail, type: blob, nullable: true }

  memory:
    budget_bytes: 128MiB
    cache_rows: 50000
    eviction: lru
    on_overflow: spill

# ---------------------------------------------------------------------------
# AI Assistant configuration
# ---------------------------------------------------------------------------
ai:
  enabled: true
  provider:
    type: local                  # local | cloud | hybrid
    model_path: models/assistant
    fallback: cloud
    cloud_endpoint: vault://ai/endpoint
    api_key: vault://ai/api_key

  capabilities:
    - name: draft
      prompt_template: "Write a draft about: {topic}. Context: {context}"
      output: insert_at_cursor
    - name: summarize
      prompt_template: "Summarize the following: {selection}"
      output: side_panel
    - name: rewrite
      prompt_template: "Rewrite the following in {style}: {selection}"
      output: replace_selection
    - name: translate
      prompt_template: "Translate to {language}: {selection}"
      output: replace_selection
    - name: outline
      prompt_template: "Create an outline for: {topic}"
      output: insert_at_cursor
    - name: research
      prompt_template: "Research and summarize: {query}"
      output: side_panel
    - name: format_fix
      prompt_template: "Fix formatting issues in: {selection}"
      output: replace_selection

  panel:
    position: right
    width: 320
    show_context: true
    show_history: true
    max_history: 50

# ---------------------------------------------------------------------------
# Binary stream output (desktop widget)
# ---------------------------------------------------------------------------
stream:
  enabled: true
  port: 9091
  bind: 127.0.0.1
  protocol: cppux/v2
  compression: zstd
  max_frame_size: 16MiB
  widget:
    title: "LOWL Writer"
    width: 400
    height: 300
    always_on_top: false
    shows:
      - { type: document_title, binds_to: document.title }
      - { type: word_count, binds_to: document.word_count }
      - { type: sync_status, binds_to: storage.sync_status }
      - { type: ai_status, binds_to: ai.processing }

# ---------------------------------------------------------------------------
# Build and output
# ---------------------------------------------------------------------------
build:
  output: [glob_component, cppux_plugin, binary_stream]
  target: linux
  compiler: gcc
  configuration: Release
  cipher_repo: ../genetic_cipher
  cppux_source: ../cppux-native
  gen_container_source: ../gen_data_component
  sealed: false
  component_order:
    - data_layer
    - ui_components
    - ai_integration
    - stream_server
    - word_processor
```

---

## 4. Component Library

### Component Definition Format

Each component is defined in its own YAML file with this structure:

```yaml
apiVersion: genapp/v1
kind: component

metadata:
  name: text_editor
  version: 1.0.0
  category: editor
  description: Rich text editor with formatting, spell check, and AI integration

# UI surface this component provides
ui:
  widget_type: rich_text
  focusable: true
  scrollable: true

  toolbar_items:
    - { id: bold, icon: format_bold, action: toggle_bold, shortcut: "Ctrl+B" }
    - { id: italic, icon: format_italic, action: toggle_italic, shortcut: "Ctrl+I" }
    - { id: underline, icon: format_underline, action: toggle_underline, shortcut: "Ctrl+U" }

  context_menu:
    - { id: cut, label: "Cut", action: cut }
    - { id: copy, label: "Copy", action: copy }
    - { id: paste, label: "Paste", action: paste }
    - { id: separator }
    - { id: ai_rewrite, label: "AI Rewrite", action: ai_rewrite }
    - { id: ai_summarize, label: "AI Summarize", action: ai_summarize }

  keybindings:
    "Ctrl+S": save
    "Ctrl+Z": undo
    "Ctrl+Shift+Z": redo
    "Ctrl+F": find
    "Ctrl+H": replace

# Data bindings
data:
  reads:
    - { source: document.content, type: rich_text }
    - { source: document.cursor_position, type: position }
  writes:
    - { target: document.content, type: rich_text }
    - { target: document.word_count, type: integer }
    - { target: document.selection, type: text_range }

# Configuration options
options:
  spell_check: { type: bool, default: true }
  word_wrap: { type: bool, default: true }
  auto_save: { type: bool, default: true }
  auto_save_interval: { type: duration, default: "30s" }
  font_family: { type: string, default: "Inter" }
  font_size: { type: integer, default: 14, min: 8, max: 72 }
  line_spacing: { type: float, default: 1.5 }
  paragraph_spacing: { type: float, default: 8.0 }
  show_ruler: { type: bool, default: true }
  show_line_numbers: { type: bool, default: false }
  tab_width: { type: integer, default: 4 }

# Events emitted
events:
  - { name: content_changed, payload: { content: rich_text } }
  - { name: selection_changed, payload: { start: int, end: int } }
  - { name: cursor_moved, payload: { line: int, column: int } }
  - { name: save_requested, payload: {} }

# Build
build:
  dependencies: [cppux, gencontainer]
  output_type: shared
```

### Complete Component Catalog

#### Layout Components

| Component | ID | Description |
|-----------|-----|-------------|
| Toolbar | `toolbar` | Ribbon or classic toolbar with grouped actions |
| Sidebar | `sidebar` | Collapsible side panel with sections |
| Status Bar | `statusbar` | Bottom bar with labels, progress, indicators |
| Tab Bar | `tab_bar` | Multi-document tab navigation |
| Split View | `split_view` | Resizable horizontal/vertical split |
| Panel | `panel` | Dockable panel (left, right, bottom) |
| Dialog | `dialog` | Modal or modeless dialog window |

#### Editor Components

| Component | ID | Description |
|-----------|-----|-------------|
| Text Editor | `text_editor` | Rich text editing with formatting |
| Code Editor | `code_editor` | Syntax highlighting, line numbers, auto-complete |
| Spreadsheet | `spreadsheet_editor` | Grid cells with formulas, formatting |
| Markdown Editor | `markdown_editor` | Markdown with live preview |
| Form Editor | `form_editor` | Drag-and-drop form builder |

#### View Components

| Component | ID | Description |
|-----------|-----|-------------|
| List View | `list_view` | Scrollable list of items |
| Grid View | `grid_view` | Icon grid with thumbnails |
| Table View | `table_view` | Sortable, filterable data table |
| Tree View | `tree_view` | Hierarchical tree navigation |
| Calendar View | `calendar_view` | Month/week/day calendar |
| Timeline View | `timeline_view` | Horizontal timeline with events |
| Kanban View | `kanban_view` | Drag-and-drop columns |

#### Media Components

| Component | ID | Description |
|-----------|-----|-------------|
| Image Viewer | `image_viewer` | Zoom, pan, rotate, basic edits |
| Video Player | `video_player` | Playback with timeline scrubber |
| Audio Player | `audio_player` | Waveform display, playback |
| Image Editor | `image_editor` | Layers, filters, adjustments |
| Video Editor | `video_editor` | Multi-track timeline editing |
| Audio Editor | `audio_editor` | Multi-track audio editing |
| 3D Viewer | `viewer_3d` | 3D model viewer with orbit controls |

#### Chart & Visualization

| Component | ID | Description |
|-----------|-----|-------------|
| Chart View | `chart_view` | Bar, line, pie, scatter, area charts |
| Graph Renderer | `graph_renderer` | Vector graphics rendering (Cairo/Skia) |
| Presentation View | `presentation_view` | Slide-based presentation display |
| Map View | `map_view` | Interactive map with markers and routes |
| Diagram View | `diagram_view` | Flowcharts, org charts, mind maps |

#### AI Components

| Component | ID | Description |
|-----------|-----|-------------|
| AI Assistant | `ai_assistant` | Chat panel with context awareness |
| AI Suggestion Bar | `ai_suggestion_bar` | Inline suggestions while typing |
| AI Review Panel | `ai_review_panel` | Side-by-side comparison of drafts |
| AI Action Menu | `ai_action_menu` | Context menu of AI operations |

#### Navigation & Project

| Component | ID | Description |
|-----------|-----|-------------|
| File Explorer | `file_explorer` | Browse project files |
| Project Navigator | `project_navigator` | Navigate project structure |
| Search Panel | `search_panel` | Full-text search with filters |
| Version History | `version_history` | Browse and restore revisions |
| Tag Manager | `tag_manager` | Tag and categorize content |

#### Point of Sale

| Component | ID | Description |
|-----------|-----|-------------|
| POS Terminal | `pos_terminal` | Touch-friendly sale interface |
| Product Grid | `product_grid` | Product catalog with images |
| Cart View | `cart_view` | Current sale items |
| Payment Panel | `payment_panel` | Payment method selection |
| Receipt View | `receipt_view` | Receipt display and printing |
| Inventory View | `inventory_view` | Stock levels and alerts |

#### Book Reader

| Component | ID | Description |
|-----------|-----|-------------|
| Book Reader | `book_reader` | EPUB/PDF reader with font control |
| Library View | `library_view` | Book collection browser |
| Annotation Panel | `annotation_panel` | Highlights, notes, bookmarks |
| Reading Progress | `reading_progress` | Progress tracking per book |

#### Community

| Component | ID | Description |
|-----------|-----|-------------|
| Feed View | `feed_view` | Activity feed with posts |
| Chat Panel | `chat_panel` | Real-time messaging |
| Profile View | `profile_view` | User profile display |
| Event Calendar | `event_calendar` | Community events |
| Directory View | `directory_view` | Member directory |

---

## 5. gen_container Data Layer

### Storage Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   gen_container facade                    │
│                                                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────┐ │
│  │   mapdb      │  │ universal_db │  │  entity_editor  │ │
│  │   (local)    │  │  (federated) │  │  (file I/O)     │ │
│  └──────┬──────┘  └──────┬──────┘  └────────┬────────┘ │
│         │                │                   │          │
│         ▼                ▼                   ▼          │
│  ┌─────────────────────────────────────────────────────┐│
│  │              webtable_system                         ││
│  │   (text entities, fuzzy match, two-way sync)         ││
│  └─────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│              Storage Backends                            │
│  ┌────────┐ ┌────────┐ ┌──────────┐ ┌───────────────┐  │
│  │ Local  │ │ SQLite │ │PostgreSQL│ │ Cloud (S3)    │  │
│  │ Files  │ │        │ │  MySQL   │ │ Object Store  │  │
│  └────────┘ └────────┘ └──────────┘ └───────────────┘  │
└─────────────────────────────────────────────────────────┘
```

### Storage Tiers

| Tier | Backend | Use Case |
|------|---------|----------|
| **Local fast** | mapdb (mmap) | Current project, undo history, cache |
| **Local structured** | sqlite | Project metadata, settings, search index |
| **Enterprise** | postgresql / mysql | Multi-user, shared projects, audit |
| **Cloud object** | S3 / GCS / Azure | Large files, media, backups |
| **Cloud sync** | gen_container sync | Bidirectional project sync |

### gen_container YAML for Application Data

```yaml
# data_layer.yaml — gen_container definition for an application
apiVersion: genapp/v1
kind: data_layer

metadata:
  name: word_processor_data
  version: 1.0.0

# Primary storage
primary:
  driver: mapdb
  path: /var/lib/lowl/projects/word_processor
  memory:
    budget_bytes: 128MiB
    cache_rows: 50000
    eviction: lru
    on_overflow: spill

# Secondary storage (for enterprise)
secondary:
  driver: postgresql
  uri: host=db.internal;db=lowl_projects
  credentials_env:
    DB_USER: vault://db/projects_user
    DB_PASS: vault://db/projects_pass
  enabled: false              # Enable for enterprise deployment

# Cloud object storage
cloud:
  provider: s3
  endpoint: vault://cloud/endpoint
  bucket: lowl-documents
  region: us-east-1
  credentials_env:
    AWS_ACCESS: vault://cloud/access_key
    AWS_SECRET: vault://cloud/secret_key

# Schema
schema:
  tables:
    documents:
      columns:
        - { name: id, type: uuid, primary_key: true }
        - { name: title, type: text, nullable: false }
        - { name: content, type: blob }
        - { name: content_format, type: text, default: "lowl_doc" }
        - { name: metadata, type: json }
        - { name: created_at, type: datetime, default: now }
        - { name: modified_at, type: datetime, default: now }
        - { name: version, type: integer, default: 1 }
        - { name: parent_id, type: uuid, nullable: true }
        - { name: cloud_uri, type: text, nullable: true }
        - { name: sync_status, type: text, default: "local" }
      indexes:
        - { name: idx_title, columns: [title] }
        - { name: idx_modified, columns: [modified_at] }
        - { name: idx_parent, columns: [parent_id] }

    pages:
      columns:
        - { name: id, type: uuid, primary_key: true }
        - { name: document_id, type: uuid, foreign_key: documents.id }
        - { name: page_number, type: integer }
        - { name: content, type: blob }
        - { name: layout, type: json }
      indexes:
        - { name: idx_doc_page, columns: [document_id, page_number] }

    revisions:
      columns:
        - { name: id, type: uuid, primary_key: true }
        - { name: document_id, type: uuid, foreign_key: documents.id }
        - { name: version, type: integer }
        - { name: content, type: blob }
        - { name: diff, type: blob, nullable: true }
        - { name: created_at, type: datetime }
        - { name: author, type: text }
        - { name: change_summary, type: text }

    assets:
      columns:
        - { name: id, type: uuid, primary_key: true }
        - { name: document_id, type: uuid, foreign_key: documents.id }
        - { name: asset_type, type: text }
        - { name: data, type: blob }
        - { name: mime_type, type: text }
        - { name: filename, type: text }
        - { name: thumbnail, type: blob, nullable: true }
        - { name: cloud_uri, type: text, nullable: true }

    bookmarks:
      columns:
        - { name: id, type: uuid, primary_key: true }
        - { name: document_id, type: uuid, foreign_key: documents.id }
        - { name: label, type: text }
        - { name: position, type: json }
        - { name: created_at, type: datetime }

    ai_conversations:
      columns:
        - { name: id, type: uuid, primary_key: true }
        - { name: document_id, type: uuid, foreign_key: documents.id }
        - { name: role, type: text }            # user | assistant
        - { name: content, type: text }
        - { name: action, type: text, nullable: true }
        - { name: created_at, type: datetime }

# Sync configuration
sync:
  mode: bidirectional
  conflict_resolution: ask_user
  schedule: "*/5 * * * *"     # Every 5 minutes
  on_conflict:
    strategy: keep_both       # keep_both | keep_newest | keep_local | ask_user
    rename_suffix: "_conflict"

# Publish (gen_container ABI)
publish:
  abi:
    methods:
      - name: list_documents
        signature: "(object) -> object"
        async: true
      - name: get_document
        signature: "(string) -> object"
        async: true
      - name: save_document
        signature: "(object) -> bool"
        async: false
      - name: list_revisions
        signature: "(string) -> object"
        async: true
      - name: search_documents
        signature: "(string, object) -> object"
        async: true

build:
  target: linux
  compiler: gcc
  configuration: Release
  output_type: shared
  dependencies: [gencontainer, mapdb, universal_db, cppux]
```

---

## 6. AI Assistant Integration

### AI Component YAML

```yaml
# ai_assistant.yaml — AI assistant component
apiVersion: genapp/v1
kind: component

metadata:
  name: ai_assistant
  version: 1.0.0
  category: ai

ui:
  widget_type: chat_panel
  position: right
  width: 320

  header:
    title: "AI Assistant"
    icon: ai_sparkle
    actions: [clear_history, settings, collapse]

  input:
    placeholder: "Ask AI or type / for commands..."
    multiline: true
    max_length: 4096
    attachments: true

  quick_actions:
    - { id: summarize, label: "Summarize", icon: summarize }
    - { id: rewrite, label: "Rewrite", icon: rewrite }
    - { id: translate, label: "Translate", icon: translate }
    - { id: outline, label: "Outline", icon: outline }
    - { id: research, label: "Research", icon: research }

data:
  reads:
    - { source: document.content, type: rich_text }
    - { source: document.selection, type: text_range }
    - { source: document.metadata, type: json }
  writes:
    - { target: ai_conversations, type: table }
    - { target: document.content, type: rich_text }  # when inserting

options:
  model: { type: string, default: "default" }
  context_window: { type: integer, default: 8192 }
  temperature: { type: float, default: 0.7 }
  max_tokens: { type: integer, default: 2048 }
  show_context: { type: bool, default: true }
  show_history: { type: bool, default: true }
  max_history: { type: integer, default: 50 }
  streaming: { type: bool, default: true }

provider:
  type: hybrid               # local | cloud | hybrid
  local:
    model_path: models/assistant
    device: auto             # cpu | gpu | auto
  cloud:
    endpoint: vault://ai/endpoint
    api_key: vault://ai/api_key
    model: default
  fallback: cloud            # What to use if primary fails

capabilities:
  - name: draft
    description: "Generate a draft on a topic"
    prompt: |
      Write a well-structured draft about: {topic}
      Context from the document: {context}
      Style: {style}
    output: insert_at_cursor
    shortcut: "Ctrl+Shift+D"

  - name: summarize
    description: "Summarize selected text or document"
    prompt: |
      Summarize the following concisely:
      {selection}
    output: side_panel
    shortcut: "Ctrl+Shift+S"

  - name: rewrite
    description: "Rewrite text in a different style"
    prompt: |
      Rewrite the following in {style} style:
      {selection}
    output: replace_selection
    shortcut: "Ctrl+Shift+R"

  - name: translate
    description: "Translate text to another language"
    prompt: |
      Translate to {language}:
      {selection}
    output: replace_selection
    shortcut: "Ctrl+Shift+T"

  - name: outline
    description: "Create a structured outline"
    prompt: |
      Create a detailed outline for: {topic}
      Use the document context: {context}
    output: insert_at_cursor

  - name: research
    description: "Research a topic and summarize findings"
    prompt: |
      Research and provide a comprehensive summary of: {query}
      Include key points, sources, and context.
    output: side_panel

  - name: format_fix
    description: "Fix formatting and grammar"
    prompt: |
      Fix grammar, spelling, and formatting in:
      {selection}
    output: replace_selection

  - name: continue
    description: "Continue writing from cursor"
    prompt: |
      Continue writing naturally from where the text left off.
      Previous text: {preceding_context}
    output: insert_at_cursor
    shortcut: "Ctrl+Shift+Enter"
```

---

## 7. Binary Stream Output

### Stream Server Configuration

```yaml
# stream_output.yaml — Binary stream for desktop widget
apiVersion: genapp/v1
kind: stream_output

metadata:
  name: word_processor_stream
  version: 1.0.0

server:
  name: word_processor_stream
  version: 1.0.0
  language: c++

listeners:
  - protocol: cppux_binary
    port: 9091
    bind: 127.0.0.1
    binary_format: cppux/v2
    compression: zstd
    max_frame_size: 16MiB

binary_routes:
  - path: /ux/app_state
    handler: app_state_stream
    stream_type: render
    direction: server_to_client
  - path: /ux/document_preview
    handler: doc_preview_stream
    stream_type: render
    direction: server_to_client
  - path: /ux/notifications
    handler: notification_stream
    stream_type: events
    direction: server_to_client

# Widget definition
widget:
  title: "LOWL Writer"
  width: 400
  height: 300
  always_on_top: false
  transparent: false

  layout:
    - { type: header, text: "LOWL Writer", icon: word_icon }
    - { type: label, binds_to: document.title, font_size: 16 }
    - { type: separator }
    - { type: row, children: [
        { type: label, text: "Words:", binds_to: document.word_count },
        { type: label, text: "Pages:", binds_to: document.page_count }
      ]}
    - { type: separator }
    - { type: row, children: [
        { type: icon, binds_to: storage.sync_status, size: 16 },
        { type: label, binds_to: storage.sync_status_text }
      ]}
    - { type: row, children: [
        { type: icon, binds_to: ai.status, size: 16 },
        { type: label, binds_to: ai.status_text }
      ]}
    - { type: separator }
    - { type: button, text: "Open Application", action: launch_app }
    - { type: button, text: "New Document", action: new_document }

build:
  language: c++
  target: linux
  compiler: gcc
  configuration: Release
  output_type: binary
```

---

## 8. Application Templates

### Template Registry

| Template ID | Category | Description |
|-------------|----------|-------------|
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

### Template: Word Processor

```yaml
# templates/word_processor.yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: lowl_writer
  version: 1.0.0
  category: office
  description: "Full-featured word processor with AI assistance"
  icon: assets/writer_icon.png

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
      - { name: file, items: [new, open, save, save_as, export, print] }
      - { name: edit, items: [undo, redo, cut, copy, paste, find, replace] }
      - { name: format, items: [bold, italic, underline, strikethrough,
          font_family, font_size, font_color, highlight_color] }
      - { name: paragraph, items: [align_left, align_center, align_right,
          align_justify, indent_increase, indent_decrease, bullet_list,
          numbered_list] }
      - { name: insert, items: [image, table, chart, link, footnote,
          header, footer, page_break] }
      - { name: review, items: [spell_check, word_count, ai_assist,
          track_changes, comments] }
      - { name: view, items: [zoom_in, zoom_out, fullscreen,
          sidebar_toggle, ai_toggle, focus_mode] }

  sidebar:
    position: left
    width: 260
    sections:
      - { name: document_map, widget: tree_view, binds_to: document.structure }
      - { name: pages, widget: list_view, binds_to: document.pages }
      - { name: styles, widget: list_view, binds_to: document.styles }
      - { name: bookmarks, widget: list_view, binds_to: document.bookmarks }

  statusbar:
    items:
      - { type: label, binds_to: document.word_count, format: "{value} words" }
      - { type: label, binds_to: document.char_count, format: "{value} characters" }
      - { type: label, binds_to: document.page_count, format: "Page {value}" }
      - { type: separator }
      - { type: label, binds_to: document.cursor_position, format: "Ln {line}, Col {col}" }
      - { type: separator }
      - { type: label, binds_to: storage.sync_status }

components:
  - ref: text_editor
    slot: main
    config:
      mode: rich_text
      spell_check: true
      word_wrap: true
      auto_save: true
      show_ruler: true

  - ref: ai_assistant
    slot: panel
    config:
      capabilities: [draft, summarize, rewrite, translate, outline, continue]

  - ref: chart_view
    slot: dialog
    config:
      chart_types: [bar, line, pie]

  - ref: image_viewer
    slot: dialog

  - ref: file_explorer
    slot: sidebar_section

data:
  storage: gen_container
  backend: mapdb
  path: /var/lib/lowl/writer/
  cloud_sync: { enabled: true, provider: s3 }
  schema:
    tables:
      documents: { columns: [id, title, content, metadata, created_at, modified_at, version] }
      pages: { columns: [id, document_id, page_number, content, layout] }
      revisions: { columns: [id, document_id, version, content, author, created_at] }
      bookmarks: { columns: [id, document_id, label, position] }
      assets: { columns: [id, document_id, asset_type, data, mime_type] }
      ai_conversations: { columns: [id, document_id, role, content, created_at] }

ai:
  enabled: true
  provider: { type: hybrid }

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

### Template: Point of Sale

```yaml
# templates/pos_terminal.yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: lowl_pos
  version: 1.0.0
  category: commerce
  description: "Point of sale terminal with inventory and payment processing"
  icon: assets/pos_icon.png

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
      - { name: sale, items: [new_sale, hold_sale, resume_sale, void_sale] }
      - { name: products, items: [search_product, scan_barcode, add_product] }
      - { name: reports, items: [daily_report, sales_report, inventory_report] }
      - { name: settings, items: [receipt_printer, cash_drawer, tax_rates] }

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
      - { type: label, binds_to: printer.status }

components:
  - ref: product_grid
    slot: main
    config:
      columns: 4
      show_images: true
      show_prices: true
      category_filter: true

  - ref: cart_view
    slot: sidebar
    config:
      editable_quantities: true
      show_subtotal: true

  - ref: payment_panel
    slot: sidebar
    config:
      methods: [cash, credit_card, debit_card, mobile_pay, gift_card]
      split_payment: true

  - ref: receipt_view
    slot: dialog
    config:
      printer: receipt_printer_1
      paper_width: 80mm

  - ref: inventory_view
    slot: dialog
    config:
      low_stock_threshold: 5
      reorder_alert: true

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
          - { name: description, type: text }
          - { name: price, type: decimal, precision: 2 }
          - { name: cost, type: decimal, precision: 2 }
          - { name: category_id, type: uuid }
          - { name: barcode, type: text, nullable: true }
          - { name: image, type: blob, nullable: true }
          - { name: stock_quantity, type: integer, default: 0 }
          - { name: tax_rate, type: decimal, precision: 3 }
          - { name: active, type: boolean, default: true }

      sales:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: sale_number, type: integer, auto_increment: true }
          - { name: cashier_id, type: uuid }
          - { name: total, type: decimal, precision: 2 }
          - { name: tax, type: decimal, precision: 2 }
          - { name: discount, type: decimal, precision: 2 }
          - { name: payment_method, type: text }
          - { name: status, type: text }  # open, completed, voided, held
          - { name: created_at, type: datetime }
          - { name: completed_at, type: datetime, nullable: true }

      sale_items:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: sale_id, type: uuid, foreign_key: sales.id }
          - { name: product_id, type: uuid, foreign_key: products.id }
          - { name: quantity, type: integer }
          - { name: unit_price, type: decimal, precision: 2 }
          - { name: discount, type: decimal, precision: 2 }

      shifts:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: cashier_id, type: uuid }
          - { name: opened_at, type: datetime }
          - { name: closed_at, type: datetime, nullable: true }
          - { name: opening_cash, type: decimal, precision: 2 }
          - { name: closing_cash, type: decimal, precision: 2, nullable: true }

build:
  output: [glob_component, cppux_plugin]
  target: linux
  compiler: gcc
```

### Template: Book Reader

```yaml
# templates/book_reader.yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: lowl_reader
  version: 1.0.0
  category: reading
  description: "Book reader with beautiful typography and library management"
  icon: assets/reader_icon.png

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
      - { name: reading, items: [font_size_up, font_size_down, font_family,
          theme_light, theme_dark, theme_sepia] }
      - { name: navigate, items: [table_of_contents, bookmarks, notes,
          previous_chapter, next_chapter] }
      - { name: view, items: [single_page, two_page, fullscreen, ai_toggle] }

  sidebar:
    position: left
    width: 280
    sections:
      - { name: library, widget: library_view, binds_to: library.books }
      - { name: toc, widget: tree_view, binds_to: book.table_of_contents }
      - { name: bookmarks, widget: list_view, binds_to: book.bookmarks }
      - { name: notes, widget: list_view, binds_to: book.annotations }

  statusbar:
    items:
      - { type: label, binds_to: book.title }
      - { type: progress, binds_to: reading.progress, width: 200 }
      - { type: label, binds_to: reading.progress, format: "{value}%" }
      - { type: separator }
      - { type: label, binds_to: reading.time_remaining, format: "~{value} left" }

components:
  - ref: book_reader
    slot: main
    config:
      formats: [epub, pdf, mobi, txt]
      font_family: "Georgia"
      font_size: 18
      line_spacing: 1.6
      margins: { top: 40, right: 60, bottom: 40, left: 60 }
      themes:
        light: { background: "#FFFFFF", text: "#333333" }
        dark: { background: "#1A1A2E", text: "#E0E0E0" }
        sepia: { background: "#F4ECD8", text: "#5B4636" }

  - ref: library_view
    slot: sidebar
    config:
      show_covers: true
      sort_by: last_read
      group_by: collection

  - ref: annotation_panel
    slot: panel
    config:
      highlight_colors: ["#FFEB3B", "#4CAF50", "#2196F3", "#F44336", "#9C27B0"]
      note_types: [highlight, note, question, reference]

  - ref: ai_assistant
    slot: panel
    config:
      capabilities: [summarize, explain, define, discuss, quiz]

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
          - { name: metadata, type: json }
          - { name: added_at, type: datetime }
          - { name: last_read_at, type: datetime, nullable: true }
          - { name: reading_position, type: json, nullable: true }
          - { name: collection_id, type: uuid, nullable: true }

      annotations:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: book_id, type: uuid, foreign_key: books.id }
          - { name: annotation_type, type: text }
          - { name: content, type: text }
          - { name: position, type: json }
          - { name: color, type: text, nullable: true }
          - { name: created_at, type: datetime }

      collections:
        columns:
          - { name: id, type: uuid, primary_key: true }
          - { name: name, type: text }
          - { name: description, type: text, nullable: true }

build:
  output: [glob_component, cppux_plugin, binary_stream]
  target: linux
  compiler: gcc
```

### Template: Lounge / Neighborhood

```yaml
# templates/lounge.yaml
apiVersion: genapp/v1
kind: application

metadata:
  name: lowl_lounge
  version: 1.0.0
  category: community
  description: "Community lounge and neighborhood gathering space"
  icon: assets/lounge_icon.png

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
      - { name: create, items: [new_post, new_event, new_poll, share_photo] }
      - { name: messages, items: [inbox, compose, group_chat] }
      - { name: settings, items: [profile, preferences, privacy] }

  sidebar:
    position: left
    width: 240
    sections:
      - { name: spaces, widget: list_view, binds_to: community.spaces }
      - { name: members, widget: directory_view, binds_to: community.members }
      - { name: events, widget: event_calendar, binds_to: community.events }

  statusbar:
    items:
      - { type: label, binds_to: community.name }
      - { type: label, binds_to: community.online_count, format: "{value} online" }
      - { type: separator }
      - { type: label, binds_to: user.notifications_count }

components:
  - ref: feed_view
    slot: main
    config:
      post_types: [text, photo, event, poll, link]
      infinite_scroll: true
      show_reactions: true

  - ref: chat_panel
    slot: panel
    config:
      group_chat: true
      direct_messages: true
      file_sharing: true

  - ref: event_calendar
    slot: dialog
    config:
      view_modes: [month, week, list]
      rsvp: true

  - ref: directory_view
    slot: dialog
    config:
      show_profiles: true
      search_enabled: true

  - ref: map_view
    slot: dialog
    config:
      show_members: false
      show_events: true
      show_places: true

  - ref: ai_assistant
    slot: panel
    config:
      capabilities: [summarize_feed, suggest_events, draft_post, moderate]

data:
  storage: gen_container
  backend: sqlite
  path: /var/lib/lowl/lounge/
  cloud_sync: { enabled: true, provider: s3 }
  schema:
    tables:
      posts: { columns: [id, author_id, content, post_type, created_at, space_id] }
      comments: { columns: [id, post_id, author_id, content, created_at] }
      events: { columns: [id, title, description, location, start_at, end_at, organizer_id] }
      members: { columns: [id, display_name, avatar, bio, joined_at, role] }
      messages: { columns: [id, sender_id, recipient_id, content, created_at, read] }
      spaces: { columns: [id, name, description, created_by, visibility] }

build:
  output: [glob_component, cppux_plugin, binary_stream]
  target: linux
  compiler: gcc
```

---

## 9. gen_app.py Generator

### Core Structure

```python
#!/usr/bin/env python3
# gen_app.py — Application factory for connected desktop applications.
# By Anthony Matarazzo (c) 2026 · MIT

import argparse, json, os, re, sys, shutil, subprocess, hashlib
from pathlib import Path
from typing import Any, Dict, List, Optional

VERSION = "1.0.0"
SCHEMA = "genapp/v1"

EXIT_OK, EXIT_DEF, EXIT_USAGE, EXIT_BUILD = 0, 1, 2, 4

try:
    import yaml
except ImportError:
    sys.stderr.write("PyYAML required\n"); sys.exit(10)

# Component registry: maps component IDs to their definition files
COMPONENT_REGISTRY = {
    # Layout
    "toolbar": "components/layout/toolbar.yaml",
    "sidebar": "components/layout/sidebar.yaml",
    "statusbar": "components/layout/statusbar.yaml",
    "tab_bar": "components/layout/tab_bar.yaml",
    "split_view": "components/layout/split_view.yaml",
    "panel": "components/layout/panel.yaml",
    "dialog": "components/layout/dialog.yaml",
    # Editors
    "text_editor": "components/editors/text_editor.yaml",
    "code_editor": "components/editors/code_editor.yaml",
    "spreadsheet_editor": "components/editors/spreadsheet_editor.yaml",
    "markdown_editor": "components/editors/markdown_editor.yaml",
    # Views
    "list_view": "components/views/list_view.yaml",
    "grid_view": "components/views/grid_view.yaml",
    "table_view": "components/views/table_view.yaml",
    "tree_view": "components/views/tree_view.yaml",
    "calendar_view": "components/views/calendar_view.yaml",
    "timeline_view": "components/views/timeline_view.yaml",
    "kanban_view": "components/views/kanban_view.yaml",
    # Media
    "image_viewer": "components/media/image_viewer.yaml",
    "video_player": "components/media/video_player.yaml",
    "audio_player": "components/media/audio_player.yaml",
    "image_editor": "components/media/image_editor.yaml",
    "video_editor": "components/media/video_editor.yaml",
    # Charts
    "chart_view": "components/charts/chart_view.yaml",
    "graph_renderer": "components/charts/graph_renderer.yaml",
    "presentation_view": "components/charts/presentation_view.yaml",
    "map_view": "components/charts/map_view.yaml",
    "diagram_view": "components/charts/diagram_view.yaml",
    # AI
    "ai_assistant": "components/ai/ai_assistant.yaml",
    "ai_suggestion_bar": "components/ai/ai_suggestion_bar.yaml",
    "ai_review_panel": "components/ai/ai_review_panel.yaml",
    # Navigation
    "file_explorer": "components/navigation/file_explorer.yaml",
    "project_navigator": "components/navigation/project_navigator.yaml",
    "search_panel": "components/navigation/search_panel.yaml",
    "version_history": "components/navigation/version_history.yaml",
    # POS
    "pos_terminal": "components/pos/pos_terminal.yaml",
    "product_grid": "components/pos/product_grid.yaml",
    "cart_view": "components/pos/cart_view.yaml",
    "payment_panel": "components/pos/payment_panel.yaml",
    "receipt_view": "components/pos/receipt_view.yaml",
    "inventory_view": "components/pos/inventory_view.yaml",
    # Reading
    "book_reader": "components/reading/book_reader.yaml",
    "library_view": "components/reading/library_view.yaml",
    "annotation_panel": "components/reading/annotation_panel.yaml",
    "reading_progress": "components/reading/reading_progress.yaml",
    # Community
    "feed_view": "components/community/feed_view.yaml",
    "chat_panel": "components/community/chat_panel.yaml",
    "profile_view": "components/community/profile_view.yaml",
    "event_calendar": "components/community/event_calendar.yaml",
    "directory_view": "components/community/directory_view.yaml",
}

def load_yaml(path):
    p = Path(path)
    if not p.is_file():
        raise Exception(f"File not found: {path}")
    return yaml.safe_load(p.read_text())

def resolve_components(spec, base_dir):
    """Resolve all component references to their definitions."""
    resolved = []
    for comp_ref in spec.get("components", []):
        ref = comp_ref.get("ref", "")
        if ref in COMPONENT_REGISTRY:
            comp_path = base_dir / COMPONENT_REGISTRY[ref]
            if comp_path.is_file():
                comp_def = load_yaml(comp_path)
                comp_def["_config"] = comp_ref.get("config", {})
                comp_def["_slot"] = comp_ref.get("slot", "main")
                resolved.append(comp_def)
            else:
                print(f"  WARN: component file not found: {comp_path}")
        else:
            print(f"  WARN: unknown component ref: {ref}")
    return resolved

def emit_application(spec, components, out_dir, diag):
    """Emit the complete application source."""
    name = spec["metadata"]["name"]
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Emit gen_container data layer
    emit_data_layer(spec, out_dir, name)

    # 2. Emit each component via gen_data_component
    for comp in components:
        emit_component(comp, out_dir, name)

    # 3. Emit the application shell (toolbar, sidebar, statusbar)
    emit_shell(spec, out_dir, name)

    # 4. Emit AI integration
    if spec.get("ai", {}).get("enabled"):
        emit_ai_integration(spec, out_dir, name)

    # 5. Emit binary stream server
    if spec.get("stream", {}).get("enabled"):
        emit_stream_server(spec, out_dir, name)

    # 6. Emit component manifest
    manifest = {
        "application": name,
        "version": spec["metadata"]["version"],
        "components": [c["metadata"]["name"] for c in components],
        "data_tables": list(spec.get("data", {}).get("schema", {}).get("tables", {}).keys()),
        "ai_enabled": spec.get("ai", {}).get("enabled", False),
        "stream_enabled": spec.get("stream", {}).get("enabled", False),
    }
    (out_dir / "app_manifest.json").write_text(json.dumps(manifest, indent=2))

def emit_data_layer(spec, out_dir, name):
    """Generate gen_container definition."""
    data = spec.get("data", {})
    schema = data.get("schema", {})

    gdc_def = {
        "metadata": {
            "name": f"{name}_data",
            "version": "1.0.0",
            "kind": "service_component",
            "description": f"Data layer for {name}",
        },
        "backends": [{
            "name": "primary",
            "driver": data.get("backend", "mapdb"),
            "uri": data.get("path", f"/var/lib/lowl/{name}/"),
        }],
        "publish": {
            "abi": {
                "methods": [
                    {"name": "query", "signature": "(string, object) -> object", "async": True},
                    {"name": "execute", "signature": "(string, object) -> bool", "async": False},
                    {"name": "list_tables", "signature": "() -> object", "async": False},
                ]
            }
        },
        "build": {
            "target": "linux",
            "compiler": "gcc",
            "configuration": "Release",
            "output_type": "shared",
            "dependencies": ["gencontainer", "mapdb", "universal_db", "cppux"],
        },
    }

    comp_dir = out_dir / "components"
    comp_dir.mkdir(exist_ok=True)
    (comp_dir / f"{name}_data.yaml").write_text(
        yaml.safe_dump(gdc_def, sort_keys=False))

def emit_component(comp, out_dir, app_name):
    """Generate a single component via gen_data_component."""
    comp_name = comp["metadata"]["name"]
    comp_dir = out_dir / "components"
    comp_dir.mkdir(exist_ok=True)

    # The component YAML is already in gen_data_component format
    # Write it out for the build step
    comp_yaml = {k: v for k, v in comp.items() if not k.startswith("_")}
    (comp_dir / f"{comp_name}.yaml").write_text(
        yaml.safe_dump(comp_yaml, sort_keys=False))

def emit_shell(spec, out_dir, name):
    """Generate the application shell (window, toolbar, sidebar, statusbar)."""
    shell_code = f'''// {name}_shell.hpp — Application shell
#pragma once
#include <cppux/widget.hpp>
#include <cppux/window.hpp>
#include <cppux/layout.hpp>

namespace {name} {{

class AppShell {{
public:
    AppShell();
    bool initialize();
    void run();
    void shutdown();

private:
    cppux::Window* window_;
    cppux::Toolbar* toolbar_;
    cppux::Sidebar* sidebar_;
    cppux::StatusBar* statusbar_;
    cppux::Panel* main_panel_;
    cppux::Panel* ai_panel_;
}};

}} // namespace {name}
'''
    (out_dir / f"{name}_shell.hpp").write_text(shell_code)

def emit_ai_integration(spec, out_dir, name):
    """Generate AI assistant integration."""
    ai = spec.get("ai", {})
    ai_code = f'''// {name}_ai.hpp — AI assistant integration
#pragma once
#include <string>
#include <vector>
#include <functional>

namespace {name} {{

struct AICapability {{
    std::string name;
    std::string prompt_template;
    std::string output_mode;  // insert_at_cursor, replace_selection, side_panel
    std::string shortcut;
}};

class AIAssistant {{
public:
    AIAssistant();
    bool initialize(const std::string& provider_type);
    std::string execute(const std::string& capability,
                       const std::map<std::string, std::string>& params);
    void set_context(const std::string& document_content);

private:
    std::vector<AICapability> capabilities_;
    std::string provider_type_;
    void* model_handle_;
}};

}} // namespace {name}
'''
    (out_dir / f"{name}_ai.hpp").write_text(ai_code)

def emit_stream_server(spec, out_dir, name):
    """Generate binary stream server configuration."""
    stream = spec.get("stream", {})
    stream_def = {
        "server": {"name": f"{name}_stream", "version": "1.0.0", "language": "c++"},
        "listeners": [{
            "protocol": "cppux_binary",
            "port": stream.get("port", 9090),
            "bind": stream.get("bind", "127.0.0.1"),
            "binary_format": stream.get("protocol", "cppux/v2"),
            "compression": stream.get("compression", "zstd"),
        }],
        "binary_routes": [
            {"path": "/ux/app_state", "handler": "app_state", "stream_type": "render"},
            {"path": "/ux/notifications", "handler": "notifications", "stream_type": "events"},
        ],
        "build": {
            "language": "c++",
            "target": "linux",
            "compiler": "gcc",
            "configuration": "Release",
            "output_type": "binary",
        },
    }

    (out_dir / f"{name}_stream.yaml").write_text(
        yaml.safe_dump(stream_def, sort_keys=False))

def cmd_build(args):
    spec = load_yaml(args.definition)
    base_dir = Path(args.definition).parent
    out_dir = Path(args.out) if args.out else Path("gen") / spec["metadata"]["name"]

    print(f"=== gen_app v{VERSION} ===")
    print(f"  application: {spec['metadata']['name']}")
    print(f"  category:    {spec['metadata'].get('category', 'unknown')}")

    # Resolve components
    components = resolve_components(spec, base_dir)
    print(f"  components:  {len(components)} resolved")

    # Emit
    diag = []
    emit_application(spec, components, out_dir, diag)

    # Build via gen_data_component
    gdc = args.gen_data_component or "gen_data_component.py"
    for comp_file in sorted((out_dir / "components").glob("*.yaml")):
        cmd = [sys.executable, gdc, str(comp_file), "--build",
               "--out", str(out_dir / "build" / comp_file.stem)]
        print(f"  building: {comp_file.name}")
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"  ERROR: {result.stderr}")

    print(f"\n  output: {out_dir}")
    return EXIT_OK

def cmd_template(args):
    templates_dir = Path(__file__).parent / "templates"
    if args.list:
        for f in sorted(templates_dir.glob("*.yaml")):
            spec = load_yaml(f)
            meta = spec.get("metadata", {})
            print(f"  {f.stem:24s} {meta.get('category', ''):12s} {meta.get('description', '')[:60]}")
        return EXIT_OK

    template_path = templates_dir / f"{args.kind}.yaml"
    if not template_path.is_file():
        print(f"Unknown template: {args.kind}")
        return EXIT_USAGE

    shutil.copy(template_path, args.output)
    print(f"template -> {args.output}")
    return EXIT_OK

def main():
    ap = argparse.ArgumentParser(prog="gen_app",
        description="Application factory for connected desktop applications.")
    ap.add_argument("--version", action="version", version=VERSION)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("build", help="Build an application")
    p.add_argument("definition")
    p.add_argument("-o", "--out")
    p.add_argument("--gen-data-component", default="gen_data_component.py")
    p.add_argument("--verbose", action="store_true")
    p.set_defaults(fn=cmd_build)

    p = sub.add_parser("template", help="List or copy a template")
    p.add_argument("--kind", default="word_processor")
    p.add_argument("-o", "--output", default="application.yaml")
    p.add_argument("--list", action="store_true")
    p.set_defaults(fn=cmd_template)

    args = ap.parse_args()
    return args.fn(args)

if __name__ == "__main__":
    sys.exit(main())
```

---

## 10. Component Orchestrator

The orchestrator is the YAML that ties everything together. It references components by name, places them in slots, and configures them:

```yaml
# The orchestrator pattern:
# 1. Each component has its own YAML with options
# 2. The application YAML references components and overrides config
# 3. gen_app resolves references, merges configs, and emits code

components:
  # Reference a component by its registry ID
  - ref: text_editor
    slot: main                    # Where it goes in the layout
    config:                       # Override component defaults
      spell_check: true
      font_size: 16

  - ref: chart_view
    slot: dialog                  # Opens as a dialog
    config:
      chart_types: [bar, line, pie, scatter, area]

  - ref: ai_assistant
    slot: panel                   # Docked panel
    config:
      capabilities: [draft, summarize, rewrite, translate]
      streaming: true
```

### Slot Types

| Slot | Placement | Behavior |
|------|-----------|----------|
| `main` | Center content area | Primary workspace |
| `panel` | Docked panel (left/right/bottom) | Collapsible |
| `sidebar` | Within sidebar | Section in sidebar |
| `sidebar_section` | Sidebar subsection | Tree/list content |
| `dialog` | Modal or modeless dialog | Opens on demand |
| `embedded` | Inside another component | Inline rendering |
| `toolbar` | Toolbar extension | Adds toolbar items |
| `statusbar` | Status bar extension | Adds status items |

---

## Summary: The Complete Pipeline

```
1. Choose a template
   gen_app.py template --kind word_processor -o my_app.yaml

2. Customize the YAML
   - Add/remove components
   - Configure data schema
   - Set AI capabilities
   - Enable/disable binary stream

3. Build
   gen_app.py build my_app.yaml -o gen/

4. Output
   gen/
   ├── my_app/
   │   ├── components/          # Component YAML definitions
   │   │   ├── text_editor.yaml
   │   │   ├── ai_assistant.yaml
   │   │   └── chart_view.yaml
   │   ├── my_app_data.yaml     # gen_container definition
   │   ├── my_app_stream.yaml   # Binary stream server
   │   ├── my_app_shell.hpp     # Application shell
   │   ├── my_app_ai.hpp        # AI integration
   │   ├── app_manifest.json    # Component inventory
   │   └── build/               # Compiled output
   │       ├── libmy_app.so     # cppux plugin
   │       ├── libmy_app_data.so
   │       └── my_app_stream    # Stream server binary

5. Deploy
   - Load .so as cppux plugin
   - Run stream server for desktop widget
   - Connect gen_container to cloud storage
```

This gives you a complete, composable system where every application is built from the same component library, uses gen_container for data, integrates AI assistance, and can render to desktop widgets via binary streams.
