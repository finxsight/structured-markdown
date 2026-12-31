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
| `tags` | String list for filters (`#hashtags` in body are also used in FIRE; see §3.4 for structured cross-link tags such as `#fin.*`, `#seg.*`, `#kpi.*`). |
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

There is **no** top-level `@plate` directive in SMD. A **plate** is an inline fenced directive block (`:::figure` … `:::`) written directly inside a `@block` body to pair structured tables/charts with display options and row-, cell-, or column-linked commentary.

### 3.1 Example plate (hierarchical table with row, cell, and column sentiment notes)

```markdown
:::figure id=fig-segment-breakdown kind=table
title: GS.US — Q3 FY2026 Segment Breakdown
caption: Hierarchical mix by operating segment and line of business.
source: Financial facts ledger, Q3 FY2026 earnings release

:::chart
show_table: true
show_notes: true
show_notes_table: true
:::

| id | indent | row_type | row_sentiment | Segment / Line | Revenue | YoY | QoQ | Share |
|---|---:|---|---:|---|---:|---:|---:|---:|
| grp-segments | 0 | group | 0.00 | **Operating Segments** | | | | |
| gbm | 0 | item | 0.60 | **Global Banking & Markets** | $12.71B | +25.0% | -11.9% | 68.0% |
| gbm-eq | 1 | item | 0.80 | Equities | $4.93B | +31.7% | -21.0% | 26.4% |
| gbm-ib | 1 | item | 0.25 | Investment Banking Fees | $2.83B | +6.4% | +10.2% | 15.2% |
| awm | 0 | item | 0.45 | **Asset & Wealth Management** | $5.20B | +18.3% | +6.3% | 27.8% |
| total-rev | 0 | total | 0.35 | **Consolidated Net Revenues** | $18.68B | +23.0% | -8.2% | 100.0% |

:::note id=@QoQ sentiment=-0.20 label="Sequential Run-Rate"
Q3 stepped down from a record Q2 trading base; sequential comparisons isolate underlying run-rate normalization across markets. #fin.revenue [S1]
:::

:::note id=gbm sentiment=0.60 label="Global Banking & Markets"
Record financing balances drove YoY growth while seasonal trading slowed sequentially. #seg.global_banking_and_markets #fin.revenue [S1] [S4]
:::

:::note id=gbm-eq@QoQ sentiment=-0.35 label="Equities QoQ Step-Down"
The -21.0% sequential normalization from a record Q2 intermediation quarter is the key Q4 watch item. #seg.global_banking_and_markets.equities #kpi.equities_financing [S4]
:::

:::note id=awm@YoY sentiment=0.65 label="AWM Durability"
Management fees and incentive fees grew 18.3% YoY with record AUS, cushioning markets cyclicality. #seg.asset_and_wealth_management #kpi.assets_under_supervision [S1] [S4]
:::
:::
```

> **Authoring convention (table compactness):** Do **not** add a dedicated `Sources` column to tables. Put `[S#]` citation links and `#fin.*` / `#seg.*` / `#kpi.*` cross-link hashtags inside the `:::note` entries below the table (`show_notes_table: true`) so tables stay compact and legible.

### 3.2 Canonical plate kinds (aligned with FIRE `shell/lib/smd_figure.py`)

| `kind` | Purpose | Key columns / options |
|--------|---------|-----------------------|
| `line_bar` *(default)* | Bar & line combo charts | `id`, `series_label`, `series_type` (`bar` or `line`), `color`, period columns (`periods: [...]`) |
| `stacked` | Stacked vertical bar chart | `id`, `series_label`, `color`, period columns, optional `stack` / `stack_mode` |
| `pie` | Single-period pie / donut chart | `id`, `series_label`, `color`, `period: <col>` in `:::chart` |
| `treemap` | Area-proportional treemap | `id`, `series_label`, `color`, `period: <col>`, optional `stack: percent` |
| `bridge` | Waterfall / variance bridge | `id`, `step`/`label`, `value`, `color`; level ids: `open`, `close`, `start`, `end`, `total`, `opening`, `closing` |
| `timeline` | Horizontal milestone rail | `id`, `date` *(required)*, `color`, `title`, `content` |
| `table` | Structured / hierarchical table with row, cell & column notes | Optional `id`, `indent`, `level`, `row_type`, `row_sentiment`, `parent_id` (hidden in preview) |
| `heatmap` | Color-scaled matrix heatmap | `id`, `series_label`, period columns, `heatmap_scale: sequential` |

> **Important:** Do **not** use `kind=bar`, `kind=line`, `kind=column`, or `kind=chart` — bar and line charts both use `kind=line_bar` with per-row `series_type: bar` or `series_type: line`.

### 3.3 Plate structure, hierarchical tables & sentiment notes

- **Opening line:** `:::figure id=<unique-id> kind=<kind>` with optional `key=value` / `key="value"` attributes (`id` required; `kind` defaults to `line_bar`).
- **Metadata lines:** `title:`, `unit:`, `caption:`, `source:`, `href:`, `source_url:`, `stack:`, `stack_mode:`, `series_column_display_label:`.
- **Nested `:::chart` block (optional):** `key: value` display options (`show_table`, `show_notes`, `show_notes_table`, `period`, `periods`, `stack`, `heatmap_scale`).
- **Nested `:::series_column_display_label` block (optional):** overrides the linked table heading for `series_label`.
- **Data table:** Markdown table; `id` column is required for all kinds except `table`.
  - **Hidden table metadata columns** (hidden across **all** plate kinds including `kind=table`): `id`, `indent`, `level`, `row_type`, `row_sentiment`, `parent_id`.
    - `indent` (or `level`): integer `0`–`4` controlling visual left-indentation of the primary label column for parent/child hierarchies (e.g., Operating Segment → Sub-segment / Product / Geography).
    - `row_type`: `group` (full-width section divider row when trailing cells are empty), `item` (default), `subtotal`, or `total` (emphasized summary row).
    - `row_sentiment`: float in `[-1.0, 1.0]` tinting the row background when no row-level `:::note` overrides it.
    - `parent_id`: optional parent row `id` for machine-readable hierarchy traversal.
  - **Reserved chart styling columns** (hidden from rendered tables on non-`table` kinds): `series_type`, `color`, `width`, `stroke_width`, `stroke_dash`, `opacity`, `point_size`, `bar_width`, `stack_order`, `hidden`, `fill`, `stroke`, `dash`.
  - For single-period mix charts (`treemap`, `pie`), authors SHOULD include only top-level rows (`indent = 0`) so totals are not double-counted.
- **Nested `:::note` blocks (optional):**
  - **Target syntax (`id=`):**
    - Row note: `:::note id=<row-id> [sentiment=<float>] [label="Display Label"] [role=driver|watch|context]`
    - Cell note: `:::note id=<row-id>@<col> [sentiment=<float>] [label="Display Label"]`
    - Column note: `:::note id=@<col> [sentiment=<float>] [label="Display Label"]`
    - `<col>` matches table column headers case-insensitively or by normalized `snake_case` slug (e.g., `@QoQ`, `@yoy`, `@net_margin` for `Net Margin`).
  - **Sentiment coloring:** `sentiment` is a continuous float in `[-1.0, 1.0]`. Viewers classify `>= +0.15` as **positive** (green tint), `<= -0.15` as **negative** (red tint), and values in between as **neutral** (amber/slate tint), scaling opacity with `|sentiment|`. When multiple levels apply to a cell, **cell sentiment takes precedence over column and row sentiment**.
  - **Footer notes list:** When `show_notes_table: true` is set in `:::chart`, viewers render an ordered notes list beneath the table displaying the note badge, target label, optional sentiment pill, prose, clickable `[S#]` citations, and inline `#hashtag` chips.
- **Closing line:** matching `:::` at nesting depth 0. Parsers MUST track nested `:::` depth so inner `:::chart`, `:::note`, and `:::series_column_display_label` blocks do not close the outer `:::figure`.
- **Citations:** Inside prose and `:::note` bodies, use standard Markdown links with optional tooltip titles — e.g. `[S1](lance://financial_facts/GS.US/2026-09-30 "Financial Facts Ledger · 2026-09-30")` or `[S3](fire-cloud://... "Company Document ...")` — supporting `https://`, `#block-<id>`, and custom app URI schemes. Viewers SHOULD render `[S#]` links as clickable citation pills with hover tooltips while rejecting unsafe schemes (`javascript:`, `vbscript:`, `data:`).

### 3.4 Cross-Link Hashtags (`#fin.*`, `#seg.*`, `#kpi.*`)

To enable deterministic post-processing cross-linking between narrative commentary (prose, Q&A verdicts, `:::note` annotations) and structured financial statements, segment tables, and KPI ledgers, SMD reserves three dot-namespaced inline hashtag prefixes:

| Prefix | Target | Examples |
|---|---|---|
| `#fin.<metric>` | Financial statement line item or ratio | `#fin.revenue`, `#fin.gross_margin`, `#fin.diluted_eps`, `#fin.free_cash_flow` |
| `#seg.<segment>[.<sub_segment>]` | Company-reported operating segment, product line, or geography | `#seg.services`, `#seg.greater_china`, `#seg.global_banking_and_markets.equities` |
| `#kpi.<metric>` | Operating or non-GAAP KPI | `#kpi.cet1_ratio`, `#kpi.assets_under_supervision`, `#kpi.active_installed_base` |

- Slugs use lowercase ASCII `snake_case` (expanding `&` to `_and_` so display names like `"Global Banking & Markets"` align with canonical identifiers such as `GlobalBankingAndMarkets`).
- Downstream UIs and indexers can extract these hashtags from `@block` bodies and `:::note` blocks to surface relevant management commentary and analyst verdicts automatically while a user browses financial statements or KPI tables.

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

- **v0.2 (2027-01)** — Added hierarchical/indented tables (`indent`, `level`, `row_type`, `row_sentiment`, `parent_id`), row/cell/column `:::note` targets (`id=<row>`, `id=<row>@<col>`, `id=@<col>`) with continuous `sentiment` coloring (`-1.0`..`+1.0`), table-footer source linking (`show_notes_table: true`, omitting redundant `Sources` columns), and `#fin.*` / `#seg.*` / `#kpi.*` cross-link hashtags.
- **v0.2 (2026-12)** — Terminology updated to **Structured Markdown (SMD)**; clarified that plates are inline `:::figure` / `:::chart` / `:::note` blocks (no top-level `@plate`); added SQLite + FTS5 indexing spec and PDF/Markdown converter docs.
- **v0.2 (2026-09)** — `@document` preamble, `_id`, `section_type`, `document_type`, optional block `---`, inline `===` annotations.
- **v0.1 (2026-06)** — Superseded public draft (graph-theory experiment; not used in FIRE).
