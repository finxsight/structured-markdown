"""Tests for the SMD converter (Markdown & PDF -> SMD) and @plate parsing."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from structured_markdown import (
    parse_smd,
    ParseError,
    markdown_to_smd,
    pdf_to_smd,
    convert_file,
    SMDIndexer,
)


def test_parse_plate():
    text = """@document
{
    "document_id": "doc-plates",
    "schema_version": "0.2"
}
---

@block
{
    "block_id": "b-001",
    "type": "summary"
}
---
Revenue rose 12% YoY.

@plate
{
    "plate_id": "p-kpi",
    "plate_type": "kpi",
    "title": "Headline Metrics",
    "source_blocks": ["b-001"],
    "layout": "horizontal"
}
---
Key metric summary plate.
"""
    doc = parse_smd(text)
    assert len(doc.blocks) == 1
    assert len(doc.plates) == 1
    assert doc.plates[0].plate_id == "p-kpi"
    assert doc.plates[0].plate_type == "kpi"
    assert doc.plates[0].source_blocks == ["b-001"]
    assert "Key metric" in doc.plates[0].body_text


def test_duplicate_plate_id_raises():
    text = """@plate
{
    "plate_id": "p-dup",
    "plate_type": "card"
}
---
One

@plate
{
    "plate_id": "p-dup",
    "plate_type": "table"
}
---
Two
"""
    with pytest.raises(ParseError):
        parse_smd(text)


def test_markdown_to_smd_roundtrip():
    md = """# Q2 Research Note

Intro paragraph.

## Margins

Margins expanded by 50bp.

```python
print("keep fence intact")
## not a heading
```

---

## Outlook

Guidance remains positive.
"""
    smd_text = markdown_to_smd(md, source="q2_note.md")
    doc = parse_smd(smd_text)

    assert len(doc.documents) == 1
    assert doc.documents[0].header["title"] == "Q2 Research Note"
    assert doc.documents[0].header["schema_version"] == "0.2"
    assert len(doc.blocks) == 3
    assert doc.blocks[0].header["title"] == "Q2 Research Note"
    assert doc.blocks[1].header["title"] == "Margins"
    assert "## not a heading" in doc.blocks[1].body_text
    assert doc.blocks[2].header["title"] == "Outlook"


def _make_minimal_pdf(path: Path, page_texts: list[str]) -> None:
    """Write a minimal valid multi-page PDF without external dependencies."""
    objects: list[bytes] = []

    def add_obj(body: str | bytes) -> int:
        data = body.encode("latin-1") if isinstance(body, str) else body
        objects.append(data)
        return len(objects)

    catalog_id = add_obj("")  # placeholder 1
    pages_id = add_obj("")    # placeholder 2
    font_id = add_obj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    page_ids = []
    for txt in page_texts:
        escaped = txt.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET\n".encode("latin-1")
        content_id = add_obj(
            f"<< /Length {len(stream)} >>\nstream\n".encode("latin-1")
            + stream
            + b"endstream"
        )
        page_id = add_obj(
            f"<< /Type /Page /Parent {pages_id} 0 R "
            f"/MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
            f"/Contents {content_id} 0 R >>"
        )
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[catalog_id - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("latin-1")
    objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("latin-1")

    buf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(len(buf))
        buf.extend(f"{idx} 0 obj\n".encode("latin-1"))
        buf.extend(obj)
        buf.extend(b"\nendobj\n")

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))

    buf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    path.write_bytes(bytes(buf))


def test_pdf_to_smd_and_index(tmp_path: Path):
    pdf_path = tmp_path / "sample_report.pdf"
    _make_minimal_pdf(pdf_path, ["Page one revenue growth.", "Page two margin expansion."])

    smd_out = tmp_path / "sample_report.smd"
    smd_text = convert_file(pdf_path, smd_out)

    assert smd_out.exists()
    doc = parse_smd(smd_text)
    assert len(doc.documents) == 1
    assert doc.documents[0].header["type"] == "pdf_document"
    assert len(doc.blocks) == 2
    assert doc.blocks[0].block_id == "p-0001"
    assert doc.blocks[0].header["page"] == 1
    assert "revenue growth" in doc.blocks[0].body_text
    assert doc.blocks[1].block_id == "p-0002"
    assert doc.blocks[1].header["page"] == 2
    assert "margin expansion" in doc.blocks[1].body_text

    # Confirm the converted PDF indexes cleanly with SMDIndexer
    idx = SMDIndexer(":memory:")
    inserted = idx.index_file(smd_out)
    assert inserted == 2
    hits = idx.search("margin")
    assert len(hits) == 1
    assert hits[0].block_id == "p-0002"
    idx.close()


def test_pdf_missing_file():
    with pytest.raises(FileNotFoundError):
        pdf_to_smd("/nonexistent/path/to/file.pdf")
