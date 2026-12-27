# Structured Markdown (SMD) — Specification v0.2

> *Terminology note: Structured Markdown was previously called Semantic Markdown. The `.smd` file extension and `SMD` acronym remain unchanged.*

**Status:** Production format (FIRE)  
**Extension:** `.smd`  
**MIME (informal):** `text/vnd.structured-markdown`  
**License:** Apache-2.0

---

## 1. Overview & Basics of Block-Based / Structured Markdown

Plain Markdown treats a file as one flat text stream. Every downstream tool—an agent, a search index, a dashboard, or a viewer—has to re-parse, chunk, and guess structure from formatting cues.

**Structured (block-based) Markdown** embeds structure directly in plain text:

1. **One file, self-describing entities.** An SMD file is a UTF-8 text document made of:
   - Optional **`@document`** — file-level JSON metadata and an optional **title preamble**.
   - Zero or more **`@block`** sections — addressable JSON metadata + Markdown body (which may include inline **`:::figure`** plates).
2. **Three layers in one artifact.**
   - **Human layer** — clean, familiar Markdown in every body.
   - **Machine layer** — strict RFC 8259 JSON headers for deterministic parsing, filtering, and indexing.
   - **Memory / state layer** — stable block IDs (`_id`) allow patching, enriching, and indexing individual blocks without rewriting the whole file.
3. **Minimal syntax.** Each `@`-directive (`@document`, `@block`) starts at column 0. JSON headers are a single object `{ ... }` immediately after the directive line. A line containing only `---` may appear after JSON to separate metadata from prose (common after `@document` and optional after `@block`).
4. **Line endings & extensibility.** Line endings MAY be LF or CRLF; parsers normalize before splitting. There is no required global schema file—parsers treat unknown JSON keys as opaque application data.

### Converting from Markdown and PDF

- **Markdown (`.md`) → SMD:** split on heading boundaries (`#` / `##`) or horizontal rules (`---`) into sequential `@block` entities (`b-0001`, `b-0002`, …) under `@document`, preserving fenced code blocks intact.
- **PDF (`.pdf`) → SMD:** extract text page-by-page into addressable `@block` entities (`p-0001`, `p-0002`, …) with `page` and `position` metadata, recording extractor provenance in `@document.meta`.

Reference implementation: `src/structured_markdown/converter.py` (`markdown_to_smd`, `pdf_to_smd`, `convert_file`) and CLI (`smd convert <input.pdf|input.md> -o <output.smd>`).

---

## 2. File Layout & Format

```text
@document
{ "document_type": "background_research", "date": "2026-07-09" }
---
Optional document title (plain text, not a block)

@block
{ "_id": "8b1e2f4a-0c3d-4e5f-9a0b-1c2d3e4f5a6b", "section_type": "summary" }
---

Block body (markdown, fences, inline annotations)

@block
{ "_id": "2", "section_type": "observation" }
Body may follow JSON directly when --- is omitted
```

### 2.1 `@document`

- Appears at most once, usually at the top of the file.
- JSON holds file-level fields only (not block content).

| Key | Purpose |
|-----|---------|
| `document_type` | e.g. `background_research`, `earnings_transcript`, `wiki`, `annotations`, `pdf_document`, `markdown` |
| `date` / `datetime` | ISO date or timestamp |
| `calendar_period` | Period label when not inferable from filename |
| `read_only` | Viewer hint when true |
| `title` / `source` | Optional display title and source filename/URI |

Additional keys (ticker, company name, viewer `styles` / `filters`, `meta`, etc.) are allowed.

**Title preamble:** Text after `@document` JSON (and optional `---`) until the first `@block`. Shown as the document title in FIRE; not indexed as its own block.

### 2.2 `@block`

Each block is independently addressable.

| Key | Purpose |
|-----|---------|
| `_id` | **Required.** UUID string or numeric string (transcript ordering). Unique within the file. Parsers also accept legacy `block_id` / `id`. |
| `section_type` | Semantic section name (`summary`, `qa`, `observation`, `operator_comment`, `page`, `section`, …). Parsers also accept legacy `type` / `block_type`. |
| `datetime` | Block timestamp (often tool-assigned). |
| `sources` | List of source paths or URIs. |
| `tags` | String list for filters (`#hashtags` in body are also used in FIRE). |
| `indexing` | Nested object; FIRE flattens known keys onto the block header. |

**Body:** Markdown after the header region. Fenced code blocks (`` ```lang ``) are typed segments.

### 2.3 Inline annotations

Analyst highlights embed in block bodies:

```text
=== {"comment":"Pricing power","sentiment_score":0.6} exact source phrase ===
```

- JSON object between `===` delimiters; `sentiment_score` typically −1..1.
- Marks MUST NOT overlap in FIRE tooling.
- PDF/HTML use sidecar `.annotations.smd` files with the same `@document` / `@block` shape.

Header-level highlight bundles are **not** part of v0.2; use inline marks or sidecars.

### 2.4 Formal grammar (EBNF)

```ebnf
smd_file    = [ document ] , { block } , EOF ;
document    = "@document" , ws , json_object , [ separator ] , preamble ;
block       = "@block"    , ws , json_object , [ separator ] , body ;
separator   = newline , "---" , [ newline ] ;
json_object = valid_rfc8259_json_object ;
```

---

## 3. Inline Plates (`:::figure`, `:::chart`, `:::note`)

There is **no** top-level `@plate` directive in SMD. A **plate** is an inline fenced directive block (`:::figure` … `:::`) written directly inside a `@block` body to pair structured tables/charts with display options and row-linked commentary.

### 3.1 Example plate

```markdown
:::figure id=fig-headline-snapshot kind=table
title: GS.US — Q3 FY2026 Snapshot
caption: Verdict: BEAT AND MAINTAIN (Sentiment +0.35) · Click numbered row markers for commentary.
source: Financial facts ledger, company release, earnings reaction tape

:::chart
show_table: true
show_notes: true
show_notes_table: true
:::

| id | Metric | Actual | YoY | QoQ | Signal |
|---|---|---:|---:|---:|---|
| revenue | **Revenue** | $18.68B | +23.0% | -8.2% | improving |
| reaction | **Stock Reaction** (`2026-10-13`, Pre/Intraday) | -0.2% (1D) | -0.2% excess | -1.0% (5D) | +0.2% 5D ex · 2.38x vol |

:::note id=revenue role=driver label="Revenue"
YoY growth is Equities-financing and incentive-fee driven; the -8.2% QoQ step-down from a record 2Q26 base is the key Q4 run-rate signal. [S1] [S3] [S4] [S15]
:::

:::note id=reaction role=watch label="Tape Reaction"
Shares closed down 0.23% (excess -0.21% vs benchmark) and -1.02% over five sessions. [S2]
:::
:::
```

### 3.2 Canonical plate kinds (aligned with FIRE `shell/lib/smd_figure.py`)

| `kind` | Purpose | Key columns / options |
|--------|---------|-----------------------|
| `line_bar` *(default)* | Bar & line combo charts | `id`, `series_label`, `series_type` (`bar` or `line`), `color`, period columns (`periods: [...]`) |
| `stacked` | Stacked vertical bar chart | `id`, `series_label`, `color`, period columns, optional `stack` / `stack_mode` |
| `pie` | Single-period pie / donut chart | `id`, `series_label`, `color`, `period: <col>` in `:::chart` |
| `treemap` | Area-proportional treemap | `id`, `series_label`, `color`, `period: <col>`, optional `stack: percent` |
| `bridge` | Waterfall / variance bridge | `id`, `step`/`label`, `value`, `color`; level ids: `open`, `close`, `start`, `end`, `total`, `opening`, `closing` |
| `timeline` | Horizontal milestone rail | `id`, `date` *(required)*, `color`, `title`, `content` |
| `table` | Structured table with row notes | Optional `id` column (hidden in preview, linked to `:::note`) |
| `heatmap` | Color-scaled matrix heatmap | `id`, `series_label`, period columns, `heatmap_scale: sequential` |

> **Important:** Do **not** use `kind=bar`, `kind=line`, `kind=column`, or `kind=chart` — bar and line charts both use `kind=line_bar` with per-row `series_type: bar` or `series_type: line`.

### 3.3 Plate structure

- **Opening line:** `:::figure id=<unique-id> kind=<kind>` with optional `key=value` / `key="value"` attributes (`id` required; `kind` defaults to `line_bar`).
- **Metadata lines:** `title:`, `unit:`, `caption:`, `source:`, `href:`, `source_url:`, `stack:`, `stack_mode:`, `series_column_display_label:`.
- **Nested `:::chart` block (optional):** `key: value` display options (`show_table`, `show_notes`, `show_notes_table`, `period`, `periods`, `stack`, `heatmap_scale`).
- **Nested `:::series_column_display_label` block (optional):** overrides the linked table heading for `series_label`.
- **Data table:** Markdown table; `id` column is required for all kinds except `table`, and reserved styling columns (`series_type`, `color`, `width`, `stroke_width`, `stroke_dash`, `opacity`, `point_size`, `bar_width`, `stack_order`, `hidden`, `fill`, `stroke`, `dash`) are hidden from rendered tables.
- **Nested `:::note` blocks (optional):** `:::note id=<row-id>[@period] role=<driver|watch|context> label="Display Label"` … `:::` (`target=` also accepted as alias for `id=`).
- **Closing line:** matching `:::` at nesting depth 0. Parsers MUST track nested `:::` depth so inner `:::chart`, `:::note`, and `:::series_column_display_label` blocks do not close the outer `:::figure`.
- **Citations:** Inside prose and `:::note` bodies, use standard Markdown links with optional tooltip titles — e.g. `[S1](lance://financial_facts/GS.US/2026-09-30 "Financial Facts Ledger · 2026-09-30")` or `[S3](fire-cloud://... "Company Document ...")` — supporting `https://`, `#block-<id>`, and custom app URI schemes. Viewers SHOULD render `[S#]` links as clickable citation pills with hover tooltips while rejecting unsafe schemes (`javascript:`, `vbscript:`, `data:`).

---

## 4. Parsing Rules (Normative)

1. Normalize line endings (`\r\n` / `\r` → `\n`).
2. Locate `@document` if present; parse the following JSON object with brace matching (strings and escapes respected).
3. **Preamble** = text from end of document JSON until the first line that is `@block`.
4. For each `@block`: parse JSON object; consume optional whitespace and a single `---` line; remainder of text until the next `@block` or EOF is the **body**.
5. If there is no `@document`, parsing begins at the first `@block`.
6. Duplicate block IDs in one file are an error for writers and MUST be rejected by strict parsers.

---

## 5. Indexing Feature

Each `@block` is already an atomic, self-describing chunk, so SMD documents can be indexed directly without chunking heuristics or external ETL.

### 5.1 Index components

| Component | Key | Purpose |
|-----------|-----|---------|
| **Chunk store** | `(doc_id, block_id)` | Durable storage of block metadata, types, dates, tags, and body text. |
| **Full-text index** | `content` (FTS5) | Ranked keyword, phrase, prefix, and boolean search over block bodies. |
| **Tag & facet index** | `tags`, `doc_type`, `block_type`, `doc_date` | Instant filtering and facet counts across documents. |

### 5.2 Reference SQLite + FTS5 schema

`src/structured_markdown/indexer.py` (`SMDIndexer`) stores blocks in SQLite with FTS5 (`porter unicode61` tokenizer) kept in sync via `AFTER INSERT`, `AFTER DELETE`, and `AFTER UPDATE` triggers:

```sql
CREATE TABLE IF NOT EXISTS chunks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    block_id    TEXT NOT NULL,
    doc_id      TEXT NOT NULL,
    doc_type    TEXT,
    block_type  TEXT,
    doc_date    TEXT,
    tags        TEXT,        /* JSON array */
    content     TEXT,
    header_json TEXT,        /* full block header */
    UNIQUE(doc_id, block_id)
);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts
USING fts5(
    content,
    content=chunks,
    content_rowid=id,
    tokenize='porter unicode61'
);
```

### 5.3 Idempotency, filtering & facets

- Indexing is **idempotent** on `(doc_id, block_id)` (`INSERT OR IGNORE`), so re-indexing files is safe.
- Multiple `.smd` files can be indexed into one SQLite database for cross-document corpus search.
- `search()` supports FTS5 queries combined with `doc_type`, `block_type`, `tags` (AND semantics), and ISO date bounds (`doc_date_from`, `doc_date_to`).
- `facets()` returns total chunk count, `doc_types`, `block_types`, date range, and tag frequency counts.

```python
from structured_markdown.indexer import SMDIndexer

idx = SMDIndexer("chunks.db")
idx.index_file("examples/Agilent_Transcript_1Q_2026.smd")
hits = idx.search("guidance margins", tags=["guidance"])
facets = idx.facets()
```

Relationships are expressed via metadata, links in markdown, and app-level indexes — not via separate edge syntax in the file.

---

## 6. Reference Implementation

This repository ships:

- `parse_smd` / `parse_file` — Python parser (`@document`, `@block`)
- `markdown_to_smd` / `pdf_to_smd` / `convert_file` — Markdown and PDF converters
- `SMDIndexer` — SQLite + FTS5 chunk & facet indexer
- `index.html` — standalone browser viewer for GitHub Pages (supports `.smd` / `.md` upload, drag-and-drop, interactive `:::figure` plates, `.smd` download, and JSON view)
- `smd` CLI — structure inspection and `smd convert`
- `smd-mcp` — experimental agent harness

Split/serialize behavior SHOULD match FIRE `shell/lib/smd_blocks.py`; when in doubt, FIRE wins for product behavior.

---

## 7. Version History

- **v0.2 (2026-12)** — Terminology updated to **Structured Markdown (SMD)**; clarified that plates are inline `:::figure` / `:::chart` / `:::note` blocks (no top-level `@plate`); added SQLite + FTS5 indexing spec and PDF/Markdown converter docs.
- **v0.2 (2026-09)** — `@document` preamble, `_id`, `section_type`, `document_type`, optional block `---`, inline `===` annotations.
- **v0.1 (2026-06)** — Superseded public draft (graph-theory experiment; not used in FIRE).
