"""
SMD Parser — reference implementation for Structured Markdown (v0.2, FIRE-aligned).

Parses .smd text into lightweight namespace objects:

    @document { json }  [---]  [title preamble]
    @block { json }  [---]  body …

Plates live inline inside ``@block`` bodies using fenced ``:::figure ... :::``
containers (with optional nested ``:::chart`` and ``:::note`` blocks).

Block identity: ``_id`` (preferred), then ``block_id``, then ``id``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any, List, Optional, Tuple

# ======================================================================
# Parse exceptions
# ======================================================================

class ParseError(Exception):
    """Raised when an SMD file cannot be parsed correctly."""

    def __init__(self, message: str, line: int | None = None):
        self.line = line
        prefix = f"Line {line}: " if line is not None else ""
        super().__init__(f"{prefix}{message}")


class DuplicateBlockIdError(ParseError):
    """Raised when two blocks in the same document share an id."""

    def __init__(self, block_id: str, line: int | None = None):
        self.block_id = block_id
        super().__init__(f"Duplicate block id: '{block_id}'", line=line)


class MalformedJsonError(ParseError):
    """Raised when a JSON header cannot be parsed."""

    def __init__(self, raw: str, inner: str, line: int | None = None):
        super().__init__(
            f"Malformed JSON header: {inner}\n  Raw header: {raw[:120]}",
            line=line,
        )


class MissingSeparatorError(ParseError):
    """Raised when @block JSON cannot be read."""

    def __init__(self, entity_type: str, block_id: str | None = None, line: int | None = None):
        suffix = f" ({block_id=})" if block_id else ""
        super().__init__(
            f"@{entity_type} missing valid JSON header{suffix}",
            line=line,
        )


_RE_DOC = re.compile(r"^@document\s*$", re.MULTILINE)
_RE_BLOCK = re.compile(r"^@block\s*$", re.MULTILINE)
_FENCED_BLOCK = re.compile(r"```(\w*)\n(.*?)```", re.DOTALL)
_RE_DIRECTIVE_OPEN = re.compile(r"^:::([a-zA-Z][\w-]*)\b")


def _extract_json_object(text: str) -> Tuple[Optional[str], int]:
    """Return (json_str, end_index_in_text) for a leading `{` object."""
    stripped = text.lstrip()
    if not stripped or stripped[0] != "{":
        return None, 0
    leading_ws = len(text) - len(stripped)
    depth = 0
    in_string = False
    escape = False
    for i, ch in enumerate(stripped):
        if escape:
            escape = False
            continue
        if ch == "\\" and in_string:
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return stripped[: i + 1], leading_ws + i + 1
    return None, 0


def _block_id_from_header(header: dict[str, Any]) -> Optional[str]:
    for key in ("_id", "block_id", "id"):
        val = header.get(key)
        if val is None or isinstance(val, bool):
            continue
        if isinstance(val, int):
            return str(val)
        if isinstance(val, float) and val.is_integer():
            return str(int(val))
        s = str(val).strip()
        if s:
            return s
    return None


def _block_type_from_header(header: dict[str, Any]) -> Optional[str]:
    for key in ("section_type", "type", "block_type"):
        val = header.get(key)
        if val not in (None, ""):
            return str(val)
    return None


def _block(
    block_id: str,
    header: dict,
    raw_header: str,
    segments: list,
    body_text: str,
) -> SimpleNamespace:
    sentiment = None
    raw_sent = header.get("sentiment")
    if isinstance(raw_sent, (int, float)):
        sentiment = float(raw_sent)
    return SimpleNamespace(
        kind="block",
        block_id=block_id,
        header=header,
        raw_header=raw_header,
        segments=segments,
        body_text=body_text,
        tags=header.get("tags", []),
        type=_block_type_from_header(header),
        sentiment=sentiment,
    )


def _document(header: dict | None = None, raw_header: str = "") -> SimpleNamespace:
    return SimpleNamespace(
        kind="document",
        entities=[],
        header=header or {},
        raw_header=raw_header,
    )


def _finalize(doc: SimpleNamespace) -> SimpleNamespace:
    doc.blocks = [e for e in doc.entities if getattr(e, "kind", None) == "block"]
    doc.documents = [e for e in doc.entities if getattr(e, "kind", None) == "document"]
    if not getattr(doc, "header", None) and doc.documents:
        doc.header = doc.documents[0].header
    elif not getattr(doc, "header", None):
        doc.header = {}
    if not hasattr(doc, "preamble"):
        doc.preamble = ""
    return doc


def _seg(type: str, content: str) -> SimpleNamespace:
    return SimpleNamespace(type=type, content=content)


def _split_document(text: str) -> Tuple[Optional[dict], str, str, list[tuple[dict, str, str]]]:
    """Return (doc_header, doc_raw_header, preamble, blocks).

    Each item in ``blocks`` is ``(meta, raw_header, body)``.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    doc_header: Optional[dict] = None
    doc_raw_header = ""
    preamble = ""
    blocks: list[tuple[dict, str, str]] = []

    rest = text
    doc_match = _RE_DOC.search(text)
    if doc_match:
        after_doc = text[doc_match.end() :]
        json_str, json_end = _extract_json_object(after_doc)
        if json_str is not None:
            doc_raw_header = json_str
            try:
                doc_header = json.loads(json_str)
            except json.JSONDecodeError as e:
                raise MalformedJsonError(json_str, str(e))
            rest = after_doc[json_end:]
        else:
            rest = after_doc

        next_blk = _RE_BLOCK.search(rest)
        if next_blk:
            preamble = rest[: next_blk.start()]
            rest = rest[next_blk.start() :]
        else:
            preamble = rest
            rest = ""

    while rest:
        match = _RE_BLOCK.search(rest)
        if not match:
            break
        after_directive = rest[match.end() :]
        json_str, json_end = _extract_json_object(after_directive)
        if json_str is None:
            raise MissingSeparatorError("block")

        try:
            meta = json.loads(json_str)
        except json.JSONDecodeError as e:
            raise MalformedJsonError(json_str, str(e))

        after_json = after_directive[json_end:]
        sep_match = re.match(r"\s*---\s*\n?", after_json)
        body_start = json_end + (sep_match.end() if sep_match else 0)

        next_blk = _RE_BLOCK.search(after_directive, body_start)
        if next_blk:
            body = after_directive[body_start : next_blk.start()]
            rest = after_directive[next_blk.start() :]
        else:
            body = after_directive[body_start:]
            rest = ""

        blocks.append((meta, json_str, body))

    return doc_header, doc_raw_header, preamble, blocks


def parse_smd(text: str) -> SimpleNamespace:
    """Parse a complete .smd document from a string."""
    doc = _document()
    doc.entities = []
    doc.preamble = ""

    doc_header, doc_raw, preamble, raw_blocks = _split_document(text)
    doc.preamble = preamble.strip()

    if doc_header is not None:
        sub = _document(doc_header, doc_raw)
        doc.entities.append(sub)
        doc.header = doc_header

    seen_ids: set[str] = set()
    for meta, raw_header, body_text in raw_blocks:
        body_text = body_text.strip()
        segments = _parse_body_segments(body_text)

        block_id = _block_id_from_header(meta)
        if block_id is not None:
            if block_id in seen_ids:
                raise DuplicateBlockIdError(block_id)
            seen_ids.add(block_id)

        block = _block(
            block_id=block_id or "",
            header=meta,
            raw_header=raw_header,
            segments=segments,
            body_text=body_text,
        )
        doc.entities.append(block)

    return _finalize(doc)


def parse_file(path: str | Path) -> SimpleNamespace:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"SMD file not found: {path}")
    text = path.read_text(encoding="utf-8")
    return parse_smd(text)


def _split_directive_blocks(text: str) -> list:
    """Split inline ``:::directive ... :::`` containers (nesting-aware) from prose."""
    lines = text.split("\n")
    segments: list = []
    buf: list[str] = []
    i = 0

    def flush_buf() -> None:
        joined = "\n".join(buf)
        if joined.strip():
            segments.append(_seg("markdown", joined))
        buf.clear()

    while i < len(lines):
        m = _RE_DIRECTIVE_OPEN.match(lines[i].strip())
        if m:
            flush_buf()
            kind = m.group(1)
            block_lines = [lines[i]]
            depth = 1
            i += 1
            while i < len(lines) and depth > 0:
                stripped = lines[i].strip()
                if _RE_DIRECTIVE_OPEN.match(stripped):
                    depth += 1
                elif stripped == ":::":
                    depth -= 1
                block_lines.append(lines[i])
                i += 1
            segments.append(_seg(kind, "\n".join(block_lines)))
        else:
            buf.append(lines[i])
            i += 1

    flush_buf()
    return segments


def _parse_body_segments(body: str) -> list:
    if not body:
        return []

    segments: list = []
    last_end = 0

    for match in _FENCED_BLOCK.finditer(body):
        start = match.start()
        if start > last_end:
            segments.extend(_split_directive_blocks(body[last_end:start]))

        seg_type = match.group(1) or "unknown"
        content = match.group(2)
        segments.append(_seg(seg_type, content))
        last_end = match.end()

    if last_end < len(body):
        segments.extend(_split_directive_blocks(body[last_end:]))

    return segments


# ---------------------------------------------------------------------------
# Collection-level helpers
# ---------------------------------------------------------------------------

def all_tags(doc: SimpleNamespace) -> list:
    seen: set[str] = set()
    result: list = []
    for b in doc.blocks:
        for t in b.tags:
            if t not in seen:
                seen.add(t)
                result.append(t)
    return result


def filter_by_tag(doc: SimpleNamespace, tag: str) -> list:
    return [b for b in doc.blocks if tag in b.tags]


def filter_by_type(doc: SimpleNamespace, block_type: str) -> list:
    return [b for b in doc.blocks if b.type == block_type]


def filter_by_tags(doc: SimpleNamespace, tags: list, mode: str = "any") -> list:
    if mode == "any":
        return [b for b in doc.blocks if any(t in b.tags for t in tags)]
    if mode == "all":
        return [b for b in doc.blocks if all(t in b.tags for t in tags)]
    raise ValueError(f"Unknown mode: {mode}. Use 'any' or 'all'.")


def tag_co_occurrence(doc: SimpleNamespace) -> dict:
    matrix: dict = {}
    for block in doc.blocks:
        tags = block.tags
        for t1 in tags:
            if t1 not in matrix:
                matrix[t1] = {}
            for t2 in tags:
                if t1 != t2:
                    matrix[t1][t2] = matrix[t1].get(t2, 0) + 1
    return matrix


# ---------------------------------------------------------------------------
# Inline :::figure plate parser & validator (FIRE-aligned)
# ---------------------------------------------------------------------------

FIGURE_KINDS = ("line_bar", "stacked", "pie", "treemap", "bridge", "timeline", "table", "heatmap")
NOTE_ROLES = ("driver", "watch", "context")
TABLE_META_COLS = ("id", "indent", "level", "row_type", "row_sentiment", "parent_id")

_RE_FIG_ATTR = re.compile(r"""([A-Za-z_][\w-]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|(\S+))""")
_RE_SEP_CELL = re.compile(r"^:?-{3,}:?$")


def _parse_fig_attrs(raw: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for m in _RE_FIG_ATTR.finditer(raw or ""):
        out[m.group(1)] = m.group(2) if m.group(2) is not None else (m.group(3) if m.group(3) is not None else (m.group(4) or ""))
    return out


def _norm_fig_col(raw: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(raw or "").strip().lower()).strip("_")


def _fig_col_matches(headers: list[str], target_col: str) -> bool:
    t = str(target_col or "").strip().lower()
    if not t:
        return False
    nt = _norm_fig_col(t)
    for h in headers:
        hl = str(h or "").strip().lower()
        if t == hl or (nt and nt == _norm_fig_col(hl)):
            return True
    return False


def _split_note_hook(raw: str) -> tuple[str, Optional[str]]:
    hook = str(raw or "").strip()
    if "@" in hook:
        r, c = hook.split("@", 1)
        return r.strip(), (c.strip() or None)
    return hook, None


def parse_figure(raw: str) -> SimpleNamespace:
    """Parse an inline ``:::figure ... :::`` plate into structured metadata, table, and notes."""
    src = str(raw or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    lines = src.split("\n")
    if not lines or not lines[0].strip().startswith(":::figure"):
        raise ParseError("Expected :::figure opening line")

    open_attrs = _parse_fig_attrs(lines[0].strip()[len(":::figure"):].strip())
    fig_id = open_attrs.get("id", "").strip()
    kind = open_attrs.get("kind", "").strip() or "line_bar"

    body = lines[1:-1] if len(lines) > 1 and lines[-1].strip() == ":::" else lines[1:]
    meta: dict[str, str] = {}
    chart: dict[str, Any] = {}
    series_col_label = ""
    table_lines: list[str] = []
    notes: list[SimpleNamespace] = []

    i = 0
    while i < len(body):
        tr = body[i].strip()
        if tr.startswith(":::chart"):
            i += 1
            while i < len(body) and body[i].strip() != ":::":
                kv = re.match(r"^\s*([A-Za-z_][\w-]*)\s*:\s*(.+?)\s*$", body[i])
                if kv:
                    val = kv.group(2).strip()
                    if val == "true":
                        chart[kv.group(1)] = True
                    elif val == "false":
                        chart[kv.group(1)] = False
                    else:
                        chart[kv.group(1)] = val
                i += 1
            i += 1
            continue
        if tr.startswith(":::series_column_display_label"):
            rest = tr[len(":::series_column_display_label"):].strip()
            if rest:
                series_col_label = rest
            i += 1
            while i < len(body) and body[i].strip() != ":::":
                if not series_col_label and body[i].strip():
                    series_col_label = body[i].strip()
                i += 1
            i += 1
            continue
        if tr.startswith(":::note"):
            n_attrs = _parse_fig_attrs(tr[len(":::note"):].strip())
            id_row, id_col = _split_note_hook(n_attrs.get("id", ""))
            tgt_row, tgt_col = _split_note_hook(n_attrs.get("target", ""))
            row_id = tgt_row or id_row
            col_key = id_col or tgt_col or (n_attrs.get("col", "").strip() or None)
            scope = "cell" if (row_id and col_key) else ("col" if col_key else "row")
            sent_raw = n_attrs.get("sentiment", "").strip()
            sentiment: Optional[float] = None
            if sent_raw:
                try:
                    sentiment = float(sent_raw)
                except ValueError:
                    sentiment = None
            note_body: list[str] = []
            i += 1
            while i < len(body) and body[i].strip() != ":::":
                note_body.append(body[i])
                i += 1
            i += 1
            notes.append(
                SimpleNamespace(
                    scope=scope,
                    target=row_id,
                    col=col_key,
                    label=n_attrs.get("label", "").strip(),
                    role=n_attrs.get("role", "").strip() or "context",
                    sentiment=sentiment,
                    raw_sentiment=sent_raw,
                    body="\n".join(note_body).strip(),
                )
            )
            continue
        if tr.startswith("|"):
            table_lines.append(body[i])
            i += 1
            continue
        m_meta = re.match(
            r"^(title|unit|caption|source|href|source_url|stack|stack_mode|series_column_display_label)\s*:\s*(.+)$",
            tr,
            re.IGNORECASE,
        )
        if m_meta and not table_lines and not notes:
            meta[m_meta.group(1).lower()] = m_meta.group(2).strip()
        i += 1

    headers: list[str] = []
    display_headers: list[str] = []
    rows: list[dict[str, str]] = []
    if table_lines:
        raw_rows: list[list[str]] = []
        for line in table_lines:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and all(_RE_SEP_CELL.match(c.replace(" ", "")) for c in cells):
                continue
            raw_rows.append(cells)
        if raw_rows:
            display_headers = raw_rows[0]
            headers = [h.strip().lower() for h in display_headers]
            for cells in raw_rows[1:]:
                padded = list(cells) + [""] * max(0, len(headers) - len(cells))
                rows.append({headers[j]: padded[j] for j in range(len(headers))})

    return SimpleNamespace(
        id=fig_id,
        kind=kind,
        meta=meta,
        chart=chart,
        series_column_display_label=series_col_label or meta.get("series_column_display_label", ""),
        headers=headers,
        display_headers=display_headers,
        rows=rows,
        notes=notes,
        closed=len(lines) > 1 and lines[-1].strip() == ":::",
    )


def validate_figure(raw: str) -> dict[str, Any]:
    """Validate an inline ``:::figure ... :::`` plate against the v0.2 FIRE-aligned spec."""
    errors: list[str] = []
    try:
        fig = parse_figure(raw)
    except ParseError as e:
        return {"ok": False, "errors": [str(e)]}

    if not fig.id:
        errors.append(":::figure requires id=")
    if fig.kind not in FIGURE_KINDS:
        errors.append(f"Unknown figure kind: {fig.kind}")
    if not fig.closed:
        errors.append("Figure fence is not closed with :::")
    if not fig.headers:
        errors.append("Figure is missing a markdown table")
    elif fig.kind != "table" and "id" not in fig.headers:
        errors.append("Figure table must include an id column (optional only for kind=table)")
    elif not fig.rows:
        errors.append("Figure table has no data rows")
    if fig.kind == "timeline" and "date" not in fig.headers:
        errors.append("timeline figures require a date column")

    row_ids = [r.get("id", "").strip() for r in fig.rows if r.get("id", "").strip()]
    for note in fig.notes:
        if not note.target and not note.col:
            errors.append(":::note requires id=<row>, id=<row>@<col>, or id=@<col>")
        elif note.target and row_ids and note.target not in row_ids:
            errors.append(f"Note target {note.target!r} does not match any table row id")
        if note.col and fig.headers and not _fig_col_matches(fig.headers, note.col):
            errors.append(f"Note column @{note.col} does not match any table column header")
        if note.raw_sentiment:
            if note.sentiment is None or not (-1.0 <= note.sentiment <= 1.0):
                errors.append(f"Invalid note sentiment {note.raw_sentiment!r}; expected float in [-1.0, 1.0]")
        if note.role and note.role not in NOTE_ROLES:
            errors.append(f"Unknown note role {note.role!r}")

    if errors:
        return {"ok": False, "errors": errors}
    return {
        "ok": True,
        "figure": {
            "id": fig.id,
            "kind": fig.kind,
            "row_ids": row_ids,
            "note_count": len(fig.notes),
        },
    }
