"""
Structured Markdown (SMD) — Reference Implementation.

A block-addressable document format for human-agent collaboration.
(Formerly known as Semantic Markdown; the ``.smd`` extension is unchanged.)

The SMD format is self-describing — every entity carries its own JSON
header.  No separate schema/model file is needed.

Exposed API:
    parse_smd(text: str) -> SimpleNamespace
    parse_file(path: str | Path) -> SimpleNamespace
    all_tags, filter_by_tag, filter_by_type, filter_by_tags, tag_co_occurrence
    markdown_to_smd, pdf_to_smd, convert_file
    SMDAgent — MCP-style agent for enriching documents
    SMDIndexer — SQLite + FTS5 chunk indexer
    ParseError
"""

from .parser import (
    parse_smd, parse_file, parse_figure, validate_figure,
    all_tags, filter_by_tag, filter_by_type, filter_by_tags, tag_co_occurrence,
)
from .converter import markdown_to_smd, pdf_to_smd, convert_file
from .harness import SMDAgent
from .indexer import SMDIndexer, SearchHit
from .parser import ParseError

__all__ = [
    "parse_smd",
    "parse_file",
    "parse_figure",
    "validate_figure",
    "all_tags",
    "filter_by_tag",
    "filter_by_type",
    "filter_by_tags",
    "tag_co_occurrence",
    "markdown_to_smd",
    "pdf_to_smd",
    "convert_file",
    "SMDAgent",
    "SMDIndexer",
    "SearchHit",
    "ParseError",
]
