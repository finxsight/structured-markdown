<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/smd-banner-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="assets/smd-banner-light.svg">
    <img alt="Structured Markdown (SMD) — Block-addressable markdown for humans, agents, and apps" src="assets/smd-banner-light.svg" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://finxsight.github.io/structured-markdown/"><img src="https://img.shields.io/badge/Online_Viewer-Try_Live-4a6cf7?style=for-the-badge" alt="Online Viewer"></a>
  <a href="SPECIFICATION.md"><img src="https://img.shields.io/badge/Spec-v0.2-1e2444?style=for-the-badge" alt="Specification v0.2"></a>
  <a href="llm.txt"><img src="https://img.shields.io/badge/llm.txt-Agent_Guide-059669?style=for-the-badge" alt="llm.txt"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-64748b?style=for-the-badge" alt="License Apache-2.0"></a>
</p>

<p align="center">
  <strong>Block-addressable markdown for humans, agents, and apps.</strong><br>
  One plain-text <code>.smd</code> file. Readable prose for humans. Strict JSON headers for machines. Stable block IDs for agents.
</p>

<p align="center">
  <a href="https://finxsight.github.io/structured-markdown/"><strong>Live Viewer</strong></a> ·
  <a href="#how-agents-use-smd-to-take-better-notes">Agent Note-Taking</a> ·
  <a href="#build-viewers-converters--indexers-llmtxt"><code>llm.txt</code> Guide</a> ·
  <a href="SPECIFICATION.md">Specification</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="examples/">Examples</a>
</p>

> *Formerly called Semantic Markdown — the `.smd` extension and `smd` CLI remain unchanged.*
> Used in production in [FIRE](https://github.com/finxsight/fire-app) (research workspace, publishing, Shared Research).

---

## Why Structured Markdown?

Plain Markdown is great for writing once — then every downstream tool has to guess its structure, re-chunk it, parse fragile regexes, or rewrite the entire file to update one paragraph.

**Structured Markdown (`.smd`)** keeps plain Markdown readable while splitting each document into addressable **`@block`** entities with strict RFC 8259 JSON headers, optional **`@document`** metadata, and inline **`:::figure`** plates (tables, `:::chart` options, and row-linked `:::note` commentary).

| Capability | Plain Markdown (`.md`) | JSON / Database | **Structured Markdown (`.smd`)** |
|---|:---:|:---:|:---:|
| Human-readable & git-diffable | Yes | No | **Yes** |
| Deterministic per-section metadata | No | Yes | **Yes (`@block` JSON)** |
| Address / patch a single note safely | Fragile | Yes | **Yes (`_id`)** |
| Zero-ETL SQLite / FTS5 / RAG chunking | Needs heuristics | Yes | **Yes (block = chunk)** |
| Inline highlights & sentiment marks | No | Separate table | **Yes (`===` marks)** |
| Portable single file (no sidecar DB) | Yes | No | **Yes** |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/smd-architecture-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="assets/smd-architecture-light.svg">
    <img alt="SMD Architecture: Primary Note-Taking (agents, humans), Primary Document Format (transcripts), Document RAG Intermediary (financial reports, PDFs, HTMLs), and Sidecars (annotations for other formats) flowing through .smd into Browser Viewers, SQLite + FTS5 Indexes, and Agent/MCP Harnesses" src="assets/smd-architecture-light.svg" width="100%">
  </picture>
</p>

### Where We Use SMD

| Role | Use Cases |
|---|---|
| **Primary note-taking format** | Agents and humans writing durable, block-addressable research logs, observations, and working notes |
| **Primary document format** | Transcripts (speaker turns, prepared remarks, Q&A threads, sentiment & topic tags) |
| **Document RAG (intermediary format)** | Financial reports, PDFs, and HTMLs converted into clean, indexed `@block` chunks |
| **Sidecars** | `.annotations.smd` files carrying highlights, comments, and sentiment for immutable PDFs, HTMLs, or other formats |

---

## Online Viewer

Try Structured Markdown directly in your browser — zero install, client-side parsing:

### 👉 [Open the Live SMD Viewer → finxsight.github.io/structured-markdown](https://finxsight.github.io/structured-markdown/)

- **Upload or drag & drop** any `.smd`, `.md`, `.markdown`, or `.txt` file
- **Switch views** between rendered **SMD** cards, **Raw** source, and parsed **JSON**
- **Explore all 4 SMD roles** directly in the sidebar:
  - **Transcript (Primary Document):** `Agilent_Transcript_1Q_2026.smd`, `Agilent_Transcript_2Q_2026.smd`, and side-by-side Q1 vs Q2 Compare
  - **Note-Taking (Agents & Humans):** [`agent_research_notes.smd`](examples/agent_research_notes.smd) — findings, hypotheses, decisions, `thought` / `action_item` segments, and an inline `:::figure` handoff plate
  - **PDF Annotation Sidecar:** [`acme_10k_2026.annotations.smd`](examples/acme_10k_2026.annotations.smd) — page-anchored highlights, risk flags, comments, and verification checks for an immutable PDF
  - **RAG Intermediary & Plates:** [`financial_report_rag.smd`](examples/financial_report_rag.smd) — pre-chunked financial tables with `indexing` metadata; [`gs_q3_fy2026_snapshot.smd`](examples/gs_q3_fy2026_snapshot.smd) — `kind=table` snapshot plate with hover note tooltips & clickable citations; [`fire_figure_gallery.smd`](examples/fire_figure_gallery.smd) — live SVG demos of all 7 visual plate kinds (`line_bar`, `stacked`, `pie`, `treemap`, `bridge`, `timeline`, `heatmap`); [`AAPL_profile_with_chart.smd`](examples/AAPL_profile_with_chart.smd) — embedded widgets
- **Download `.smd`** directly in the browser

To run the viewer locally:

```bash
python -m http.server 8080   # open http://localhost:8080
```

---

## How Agents Use SMD to Take Better Notes

Flat Markdown memory files break down quickly in long-running agent sessions: context balloons because agents read whole files, regex edits corrupt prose, sources get detached from claims, and follow-ups disappear inside long bullet lists.

**SMD turns an agent's notes into a lightweight, git-friendly knowledge base:**

1. **Atomic `@block` entries with stable `_id`s** — Write one finding, decision, observation, or meeting note per block. Retrieve, cite, or patch a single block without rewriting the entire file.
2. **Typed headers & provenance** — Capture `section_type` (`finding`, `decision`, `hypothesis`, `risk`, `qa`, `log`), ISO `datetime`, `sources` (URLs, file paths, commit SHAs), and `tags` as deterministic JSON.
3. **Structured thinking inside prose** — Separate reasoning from conclusions using fenced typed segments (```` ```thought ````, ```` ```action_item ````, ```` ```evidence ````) that viewers and tools can style or filter independently.
4. **Grounded inline annotations** — Attach comments and sentiment directly to verbatim source quotes with non-overlapping `=== {"comment":"…","sentiment_score":0.6} exact phrase ===` marks.
5. **Inline `:::figure` plates** — Keep structured tables, `:::chart` display options, and row-linked `:::note` commentary directly inside a `@block` body rather than inventing separate layout entities.
6. **Zero-ETL searchability** — Every `@block` drops straight into SQLite + FTS5 (`SMDIndexer`) or a vector store keyed by `(doc_id, block_id)`.

### Example: Agent Research Log (`.smd`)

````smd
@document
{
  "document_type": "research_log",
  "date": "2026-12-28",
  "sources": ["https://example.com/q4-update"]
}
---
Margin Expansion Investigation — Working Log

@block
{
  "_id": "finding-001",
  "section_type": "finding",
  "datetime": "2026-12-28T09:15:00Z",
  "tags": ["margins", "pricing"],
  "sources": ["examples/Agilent_Transcript_1Q_2026.smd#7"]
}
---
Gross margin improved 140bp YoY driven by mix shift and #pricing discipline.

=== {"comment":"Management confirmed durability into 2H","sentiment_score":0.7} pricing held firm ===

```thought
Need to verify whether FX tailwinds accounted for more than 30bp of the beat.
```

```action_item
Cross-check constant-currency segment tables in the 10-Q filing.
```

@block
{
  "_id": "decision-002",
  "section_type": "decision",
  "datetime": "2026-12-28T09:42:00Z",
  "tags": ["thesis", "margins"]
}
---
Keep margin thesis **active**; schedule follow-up review after Q2 guidance.
````

### Example: Inline `:::figure` Plate

Plates live **inside a `@block` body** using fenced `:::figure` directives with optional `:::chart` display flags, a hierarchical Markdown table (`indent`, `row_type`, `row_sentiment`), and row-, cell-, or column-linked `:::note` commentary with sentiment tinting and `#fin.*` / `#seg.*` / `#kpi.*` cross-link hashtags (no top-level `@plate` directive, and no `Sources` column — sources live in the linked notes below the table):

````smd
:::figure id=fig-headline-snapshot kind=table
title: GS.US — Q3 FY2026 Snapshot
caption: Verdict: BEAT AND MAINTAIN (Sentiment +0.35) · Record Equities financing offset sequential normalization.
source: Financial facts ledger, company release, earnings reaction tape

:::chart
show_table: true
show_notes: true
show_notes_table: true
:::

| id | indent | row_type | row_sentiment | Metric | Actual | YoY | QoQ | Signal |
|---|---:|---|---:|---|---:|---:|---:|---|
| grp-core | 0 | group | 0.00 | **Core Financial Performance** | | | | |
| revenue | 0 | item | 0.45 | **Revenue** | $18.68B | +23.0% | -8.2% | improving |
| gbm | 1 | item | 0.60 | Global Banking & Markets | $12.71B | +25.0% | -11.9% | improving |
| awm | 1 | item | 0.45 | Asset & Wealth Management | $5.20B | +18.3% | +6.3% | improving |
| diluted-eps | 0 | item | 0.30 | **Diluted EPS** | $17.01 | +38.9% | -18.9% | improving |
| standardized-cet1-rati | 0 | item | -0.45 | **Standardized CET1 Ratio** | 12.4% | — | -50 bps | deteriorating |
| reaction | 0 | item | -0.15 | **Stock Reaction** (`2026-10-13`) | -0.2% (1D) | -0.2% excess | -1.0% (5D) | watch |

:::note id=@QoQ sentiment=-0.20 label="Sequential Normalization"
Q3 stepped down from a record Q2 markets base; QoQ deltas separate cyclical trading peaks from Q4 run-rate durability. #fin.revenue [S1]
:::

:::note id=revenue@YoY sentiment=0.70 label="Revenue YoY"
YoY growth (+23.0%) was Equities-financing and incentive-fee driven. #fin.revenue #seg.global_banking_and_markets [S1] [S3] [S4]
:::

:::note id=standardized-cet1-rati@QoQ sentiment=-0.50 label="Capital Buffer Step-Down"
The 50 bps sequential CET1 decline reflects balance-sheet deployment into financing; buybacks are now subordinate to franchise capital. #kpi.cet1_ratio [S1] [S15]
:::

:::note id=reaction sentiment=-0.15 label="Tape Reaction"
Shares closed down 0.23% (excess -0.21% vs benchmark) and -1.02% over five sessions despite the beat. #kpi.stock_reaction [S2]
:::
:::
````

### Safe Agent Editing via MCP (`smd-mcp`)

The included [`SMDAgent`](src/structured_markdown/harness.py) harness keeps mutations in memory and exposes discrete MCP tools so an LLM never corrupts raw file bytes:

- **Read & navigate:** `read` (paginated), `search` (`path/*?filters=type:qa,tags:guidance`), `filter_blocks`, `read_document`, `read_next_block`, `read_next_qa`
- **Enrich & patch:** `add_enrichment`, `edit_enrichment`, `del_enrichment`, `write_sentiment`, `write_tags`
- **Persist explicitly:** `save` (the only tool that writes to disk)

<details>
<summary><strong>Copy-paste prompt snippet for note-taking agents</strong></summary>

```text
Maintain notes in Structured Markdown (.smd) v0.2:
- Start each file with one @document JSON header (document_type, date, title).
- Write one atomic @block per finding, decision, log entry, or task with a unique _id,
  section_type, ISO datetime, tags array, and sources array.
- Use valid RFC 8259 JSON headers followed by `---` and clean Markdown body.
- Use ```thought and ```action_item fences for internal reasoning and next steps.
- Use non-overlapping inline marks: === {"comment":"...","sentiment_score":0.0} phrase ===
- Update existing blocks by _id rather than rewriting the whole file.
```

</details>

---

## Build Viewers, Converters & Indexers (`llm.txt`)

Building a custom local viewer, TUI, VS Code extension, PDF/transcript converter, RAG pipeline, or agent skill? Point your coding agent straight at **[`llm.txt`](llm.txt)**.

[`llm.txt`](llm.txt) is a compact, self-contained implementation blueprint covering:

- **Canonical v0.2 format & legacy alias rules** (`_id`/`block_id`/`id`, `section_type`/`type`, inline `:::figure` plates)
- **Language-agnostic parser algorithm** (brace-matched JSON extraction, optional `---`, duplicate ID checks, fence safety)
- **Local viewer blueprint** (block cards, highlights, `:::figure` / `:::chart` / `:::note` plate rendering, SMD/Raw/JSON toggle, upload/paste/download, iframe sandboxing)
- **Converter recipes** (Markdown, PDF fallback chain, transcripts, web/HTML, Slack/issues/CSV, sidecar `.annotations.smd`)
- **SQLite + FTS5 schema & hybrid RAG pattern** (idempotent `(doc_id, block_id)` keying + triggers)
- **Agent note-taking conventions & `smd-mcp` tool contract**
- **Round-trip validation commands & acceptance checklist**

---

## Syntax at a Glance

| Construct | Role | Required Keys | Notes |
|---|---|---|---|
| `@document` | File-level metadata + optional title preamble | — | At most once, at top of file; preamble is plain text before the first `@block` |
| `@block` | Atomic, addressable content unit | `_id` | Unique per file; `section_type`, `datetime`, `sources`, `tags` recommended (`---` optional) |
| `:::figure` | Inline plate inside a `@block` body | `id`, `kind` | 8 canonical kinds (`line_bar`, `stacked`, `pie`, `treemap`, `bridge`, `timeline`, `table`, `heatmap`); supports hierarchical tables (`indent`, `row_type`, `row_sentiment`) and row/cell/column sentiment notes (`id=row`, `id=row@col`, `id=@col`, `sentiment=-1..1`) |
| `#fin.*` / `#seg.*` / `#kpi.*` | Cross-link hashtags | — | Links commentary & `:::note` verdicts directly to financial statements, segments, and KPI tables |
| `[S1](uri "title")` | Clickable citation link | URI + optional title | Supports `https://` and custom app schemes (`lance://`, `fire-cloud://`, `#block-<id>`) |
| `=== {json} text ===` | Inline highlight / analyst mark | Valid JSON object | Non-overlapping; `sentiment_score` typically `-1.0` to `1.0` |
| ```` ```lang ```` | Typed segment inside block body | — | e.g., `thought`, `action_item`, `html`, `svg`, `chart`, `python`, `json` |

See **[SPECIFICATION.md](SPECIFICATION.md)** for the full normative specification and EBNF grammar.

---

## Quick Start

### Install & test

```bash
python -m pip install -e .          # add '[pdf]' for pypdf extraction
python -m pytest tests/ -q
```

### CLI

```bash
# Inspect structure, blocks, tags, and co-occurrence
smd examples/AAPL_profile_with_chart.smd
smd examples/Agilent_Transcript_1Q_2026.smd --json

# Convert PDF or Markdown -> SMD
smd convert report.pdf -o report.smd   # uses pymupdf, pdfplumber, pypdf, or pdftotext
smd convert notes.md -o notes.smd

# Start the experimental MCP server
smd-mcp
```

### Python API

```python
from structured_markdown import parse_file, convert_file, SMDIndexer

# Parse an .smd document
doc = parse_file("examples/fire_research_note.smd")
for block in doc.blocks:
    print(block.block_id, block.type, block.tags, block.body_text)

# Convert Markdown or PDF into .smd
convert_file("notes.md", "notes.smd", title="Research Notes")

# Index into SQLite + FTS5 with faceted search
idx = SMDIndexer("chunks.db")
idx.index_file("examples/Agilent_Transcript_1Q_2026.smd")
hits = idx.search("guidance margins", tags=["guidance"])
facets = idx.facets()
```

---

## Repository Layout

| Path | Role |
|------|------|
| [`llm.txt`](llm.txt) | Agent-ready guide for building local viewers, converters, indexers, and notes |
| [`SPECIFICATION.md`](SPECIFICATION.md) | Normative format specification (v0.2, FIRE-aligned; includes `:::figure` plates and indexing) |
| [`index.html`](index.html) | Standalone GitHub Pages viewer (upload `.smd`/`.md`, interactive `:::figure` plates, compare, download) |
| [`src/structured_markdown/parser.py`](src/structured_markdown/parser.py) | Reference parser (`@document`, `@block`) |
| [`src/structured_markdown/converter.py`](src/structured_markdown/converter.py) | Markdown (`.md`/`.txt`) and PDF (`.pdf`) → `.smd` converter |
| [`src/structured_markdown/indexer.py`](src/structured_markdown/indexer.py) | SQLite + FTS5 chunk index with faceted search |
| [`src/structured_markdown/harness.py`](src/structured_markdown/harness.py) | Controlled agent harness + MCP server (`SMDAgent`, `smd-mcp`) |
| [`examples/`](examples/) | Sample `.smd` documents: transcripts, agent/human notes, PDF annotation sidecar, RAG financial report, `GS.US` `:::figure` plate, and widget profile |
| [`tests/`](tests/) | Unit tests for parser, converters, and indexer |
| [`assets/`](assets/) | Light/dark logo banners and architecture diagrams |

---

## Design Principles

1. **Write-time structure** — meaning lives in headers, inline marks, and plates, not inferred post-hoc.
2. **Block is the unit** — address, filter, index, cite, and patch one block without rewriting the file.
3. **Schema-free JSON** — reserved keys are lightweight conventions; apps add whatever fields they need.
4. **Human-first body** — humans, agents, indexers, and viewers all share the exact same plain-text file.

---

## Citation

```bibtex
@software{structured_markdown,
  author = {Sandeep Muthangi},
  title = {Structured Markdown: Block-Addressable Documents for Human--Agent Workflows},
  year = {2026},
  url = {https://github.com/finxsight/structured-markdown}
}
```

## License

[Apache-2.0](LICENSE) · Production use: [FIRE](https://github.com/finxsight/fire-app)
