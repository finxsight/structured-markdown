# Structured Markdown (SMD)

**Block-addressable markdown for humans, agents, and apps.**

> *Formerly called Semantic Markdown — the `.smd` extension and `smd` CLI remain unchanged.*

Extension: `.smd` · Spec: [SPECIFICATION.md](SPECIFICATION.md) · License: Apache-2.0

SMD is plain markdown split into **blocks**. Each block has a small JSON header (`@block`) for identity and indexing; the body stays readable prose, tables, and fenced segments. File-level context lives in `@document`, and optional declarative layout/widget views live in `@plate`. No sidecar metadata file and no post-hoc ETL.

Production use: [FIRE](https://github.com/finxsight/fire-app) (research workspace, publishing, Shared Research).

## Minimal example

```smd
@document
{
  "document_type": "background_research",
  "date": "2026-07-09"
}
---
Margin mix shift — working title

@block
{
  "_id": "8b1e2f4a-0c3d-4e5f-9a0b-1c2d3e4f5a6b",
  "section_type": "summary"
}
---

Revenue growth accelerated on **pricing** and mix. See #margins in the body.

@block
{
  "_id": "2",
  "section_type": "observation"
}
---

Management guided to steady growth next quarter.
```

- **Document title** — plain text between `@document` JSON and the first `@block` (not a block).
- **Block id** — `_id` (UUID or numeric string; `block_id` / `id` also accepted).
- **Section kind** — `section_type` (lowercase_with_underscores; `type` / `block_type` also accepted).
- **Topics** — `#hashtags` in markdown; optional `tags` in JSON.
- **Inline analyst marks** — `=== {"comment":"…","sentiment_score":0.4} highlighted phrase ===`
- **Plates** — `@plate` entities (or inline `:::figure` / `:::plate` fences) for declarative views and embedded widgets.

## Repository layout

| Path | Role |
|------|------|
| `SPECIFICATION.md` | Format rules (v0.2, aligned with FIRE; includes basics, plates, and indexing) |
| `src/structured_markdown/parser.py` | Reference parser (`@document`, `@block`, `@plate`) |
| `src/structured_markdown/converter.py` | Convert PDF (`.pdf`) and plain Markdown (`.md`) to `.smd` |
| `src/structured_markdown/indexer.py` | SQLite + FTS5 block index with faceted search |
| `src/structured_markdown/harness.py` | Agent + MCP tools (experimental) |
| `index.html` | Standalone GitHub Pages viewer (upload `.smd` / `.md`, paste, convert, download) |
| `examples/` | Sample `.smd` files |

## Quick start

```bash
python -m pip install -e .
python -m pytest tests/ -q
python -m http.server 8080   # open http://localhost:8080
```

```bash
smd examples/AAPL_profile_with_chart.smd
smd convert report.pdf -o report.smd   # optional: pip install '.[pdf]' or poppler pdftotext
smd convert notes.md -o notes.smd
smd-mcp                                # MCP server (requires mcp extra)
```

**Online viewer:** [finxsight.github.io/structured-markdown](https://finxsight.github.io/structured-markdown) (GitHub Pages from `master`). Upload or drag-and-drop any `.smd` or `.md` file, paste raw text, switch between **SMD**, **Raw**, and **JSON** views, and download converted `.smd` files directly in the browser.

## Design principles

1. **Write-time structure** — meaning is carried in headers, inline marks, and plates, not inferred later.
2. **Block is the unit** — address, filter, index, and patch one block without rewriting the file.
3. **Schema-free JSON** — reserved keys are conventions; apps may add fields.
4. **Human-first body** — agents, indexers, and viewers consume the same file.

## Citation

```bibtex
@software{structured_markdown,
  author = {Sandeep Muthangi},
  title = {Structured Markdown: Block-Addressable Documents for Human--Agent Workflows},
  year = {2026},
  url = {https://github.com/finxsight/structured-markdown}
}
```
