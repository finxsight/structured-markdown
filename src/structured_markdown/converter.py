"""
SMD Converter — convert PDF and plain Markdown documents into Structured Markdown (.smd).

Supports:
    - ``markdown_to_smd(text, ...)``: Split plain Markdown into addressable ``@block``
      entities grouped under a ``@document`` header (splits on headings or ``---`` rules).
    - ``pdf_to_smd(pdf_path, ...)``: Extract PDF text page-by-page into addressable
      ``@block`` entities under a ``@document`` header. Uses whichever backend is
      available in order: ``pymupdf`` (``fitz``), ``pdfplumber``, ``pypdf``, or the
      system ``pdftotext`` command (from poppler-utils).
    - ``convert_file(input_path, output_path=None, ...)``: Dispatch by file extension.

All output conforms to Structured Markdown (SMD) v0.2 and round-trips through
:func:`structured_markdown.parse_smd`.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, List, Optional, Tuple


SCHEMA_VERSION = "0.2"

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_HR_RE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
_FENCE_RE = re.compile(r"^```")


# ---------------------------------------------------------------------------
# Serialization helper
# ---------------------------------------------------------------------------

def _slugify(value: str, max_len: int = 48) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    if not slug:
        return "doc"
    return slug[:max_len].strip("-") or "doc"


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _format_entity(keyword: str, header: dict[str, Any], body: str = "") -> str:
    header_json = json.dumps(header, indent=2, ensure_ascii=False)
    body_clean = body.strip()
    if body_clean:
        return f"@{keyword}\n{header_json}\n---\n{body_clean}"
    return f"@{keyword}\n{header_json}\n---\n"


def _split_markdown_sections(text: str, split_level: int = 2) -> List[Tuple[Optional[str], str]]:
    """Split Markdown text into (heading, body) sections without breaking code fences."""
    lines = text.splitlines()
    sections: List[Tuple[Optional[str], List[str]]] = []
    current_heading: Optional[str] = None
    current_lines: List[str] = []
    in_fence = False

    def flush() -> None:
        body = "\n".join(current_lines).strip()
        if current_heading is not None or body:
            sections.append((current_heading, current_lines.copy()))

    for line in lines:
        if _FENCE_RE.match(line.strip()):
            in_fence = not in_fence
            current_lines.append(line)
            continue

        if not in_fence:
            h_match = _HEADING_RE.match(line)
            if h_match and len(h_match.group(1)) <= split_level:
                flush()
                current_heading = h_match.group(2).strip()
                current_lines = [line]
                continue

            if _HR_RE.match(line):
                flush()
                current_heading = None
                current_lines = []
                continue

        current_lines.append(line)

    flush()
    return [(h, "\n".join(ls).strip()) for h, ls in sections]


def _extract_markdown_title(text: str, fallback: str) -> str:
    in_fence = False
    for line in text.splitlines():
        if _FENCE_RE.match(line.strip()):
            in_fence = not in_fence
            continue
        if not in_fence:
            m = _HEADING_RE.match(line)
            if m and len(m.group(1)) == 1:
                return m.group(2).strip()
    return fallback


# ---------------------------------------------------------------------------
# Markdown -> SMD
# ---------------------------------------------------------------------------

def markdown_to_smd(
    text: str,
    *,
    document_id: Optional[str] = None,
    title: Optional[str] = None,
    source: Optional[str] = None,
    doc_type: str = "markdown",
    split_level: int = 2,
    tags: Optional[List[str]] = None,
) -> str:
    """Convert a plain Markdown string into Structured Markdown (.smd).

    Args:
        text: Input Markdown text.
        document_id: Optional explicit document ID (derived from title/source otherwise).
        title: Optional document title (extracted from first ``#`` heading if omitted).
        source: Optional source filename or URI.
        doc_type: Document ``type`` field in ``@document`` header.
        split_level: Heading depth used to start new ``@block`` entities (default 2: ``#``/``##``).
        tags: Optional list of tags attached to the document header metadata.

    Returns:
        A valid ``.smd`` string.
    """
    resolved_title = title or _extract_markdown_title(text, fallback=source or "Untitled Document")
    resolved_id = document_id or _slugify(source or resolved_title)

    doc_header: dict[str, Any] = {
        "document_id": resolved_id,
        "schema_version": SCHEMA_VERSION,
        "type": doc_type,
        "title": resolved_title,
        "created": _now_iso(),
    }
    if source:
        doc_header["source"] = source
    if tags:
        doc_header["meta"] = {"tags": list(tags)}

    parts = [_format_entity("document", doc_header)]

    sections = _split_markdown_sections(text, split_level=split_level)
    if not sections and text.strip():
        sections = [(None, text.strip())]

    for idx, (heading, body) in enumerate(sections, start=1):
        block_header: dict[str, Any] = {
            "block_id": f"b-{idx:04d}",
            "document_id": resolved_id,
            "type": "section" if heading else "content",
            "position": idx,
        }
        if heading:
            block_header["title"] = heading
        parts.append(_format_entity("block", block_header, body))

    return "\n\n".join(parts) + "\n"


# ---------------------------------------------------------------------------
# PDF extraction backends
# ---------------------------------------------------------------------------

def _extract_pdf_pages_pymupdf(pdf_path: Path) -> List[str]:
    import fitz  # type: ignore[import-not-found]

    pages: List[str] = []
    with fitz.open(str(pdf_path)) as doc:
        for page in doc:
            pages.append(page.get_text("text") or "")
    return pages


def _extract_pdf_pages_pdfplumber(pdf_path: Path) -> List[str]:
    import pdfplumber  # type: ignore[import-not-found]

    pages: List[str] = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        for page in pdf.pages:
            pages.append(page.extract_text() or "")
    return pages


def _extract_pdf_pages_pypdf(pdf_path: Path) -> List[str]:
    from pypdf import PdfReader  # type: ignore[import-not-found]

    reader = PdfReader(str(pdf_path))
    return [(page.extract_text() or "") for page in reader.pages]


def _extract_pdf_pages_pdftotext(pdf_path: Path) -> List[str]:
    result = subprocess.run(
        ["pdftotext", "-layout", str(pdf_path), "-"],
        check=True,
        capture_output=True,
        text=True,
    )
    raw = result.stdout
    # pdftotext separates pages with form-feed (\f)
    pages = raw.split("\f")
    # Drop trailing empty page produced by final form-feed
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    return pages


def _extract_pdf_pages(pdf_path: Path) -> Tuple[List[str], str]:
    """Extract text pages from a PDF using the first available backend."""
    for name, fn in (
        ("pymupdf", _extract_pdf_pages_pymupdf),
        ("pdfplumber", _extract_pdf_pages_pdfplumber),
        ("pypdf", _extract_pdf_pages_pypdf),
    ):
        try:
            return fn(pdf_path), name
        except ImportError:
            continue

    if shutil.which("pdftotext"):
        return _extract_pdf_pages_pdftotext(pdf_path), "pdftotext"

    raise RuntimeError(
        "No PDF extraction backend available. Install one with:\n"
        "  pip install 'structured-markdown[pdf]'  (installs pypdf)\n"
        "or install PyMuPDF (pymupdf), pdfplumber, or poppler-utils (pdftotext)."
    )


def _clean_page_text(text: str) -> str:
    """Normalize line endings and collapse excessive blank lines from PDF text."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.splitlines()]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


# ---------------------------------------------------------------------------
# PDF -> SMD
# ---------------------------------------------------------------------------

def pdf_to_smd(
    pdf_path: str | Path,
    *,
    document_id: Optional[str] = None,
    title: Optional[str] = None,
    doc_type: str = "pdf_document",
    include_empty_pages: bool = False,
    tags: Optional[List[str]] = None,
) -> str:
    """Convert a PDF file into Structured Markdown (.smd).

    Each page becomes an addressable ``@block`` entity with ``page`` number,
    ``position``, and ``type: "page"`` under a ``@document`` container.

    Args:
        pdf_path: Path to the input ``.pdf`` file.
        document_id: Optional explicit document ID.
        title: Optional document title (defaults to filename stem).
        doc_type: Document ``type`` field in ``@document`` header.
        include_empty_pages: Emit blocks for blank pages if ``True``.
        tags: Optional tags to attach to the document metadata.

    Returns:
        A valid ``.smd`` string.
    """
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF file not found: {path}")

    pages, backend = _extract_pdf_pages(path)

    resolved_title = title or path.stem.replace("_", " ").replace("-", " ").strip() or path.name
    resolved_id = document_id or _slugify(path.stem)

    meta: dict[str, Any] = {
        "page_count": len(pages),
        "extractor": backend,
    }
    if tags:
        meta["tags"] = list(tags)

    doc_header: dict[str, Any] = {
        "document_id": resolved_id,
        "schema_version": SCHEMA_VERSION,
        "type": doc_type,
        "title": resolved_title,
        "source": path.name,
        "created": _now_iso(),
        "meta": meta,
    }

    parts = [_format_entity("document", doc_header)]

    position = 0
    for page_num, raw_page in enumerate(pages, start=1):
        body = _clean_page_text(raw_page)
        if not body and not include_empty_pages:
            continue

        position += 1
        block_header: dict[str, Any] = {
            "block_id": f"p-{page_num:04d}",
            "document_id": resolved_id,
            "type": "page",
            "page": page_num,
            "position": position,
        }
        parts.append(_format_entity("block", block_header, body))

    return "\n\n".join(parts) + "\n"


# ---------------------------------------------------------------------------
# Unified file conversion
# ---------------------------------------------------------------------------

def convert_file(
    input_path: str | Path,
    output_path: str | Path | None = None,
    *,
    title: Optional[str] = None,
    document_id: Optional[str] = None,
    tags: Optional[List[str]] = None,
) -> str:
    """Convert a ``.pdf``, ``.md``, or ``.markdown`` file to Structured Markdown (.smd).

    If ``output_path`` is provided, the resulting SMD text is written there as UTF-8.
    """
    src = Path(input_path)
    if not src.exists():
        raise FileNotFoundError(f"Input file not found: {src}")

    suffix = src.suffix.lower()
    if suffix == ".pdf":
        smd_text = pdf_to_smd(src, title=title, document_id=document_id, tags=tags)
    elif suffix in (".md", ".markdown", ".txt"):
        md_text = src.read_text(encoding="utf-8")
        smd_text = markdown_to_smd(
            md_text,
            title=title,
            document_id=document_id,
            source=src.name,
            tags=tags,
        )
    else:
        raise ValueError(
            f"Unsupported input format '{suffix}'. Supported: .pdf, .md, .markdown, .txt"
        )

    if output_path is not None:
        dst = Path(output_path)
        dst.write_text(smd_text, encoding="utf-8")

    return smd_text
