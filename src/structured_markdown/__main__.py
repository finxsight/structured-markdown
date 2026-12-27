"""
CLI entry point for Structured Markdown (SMD).

Usage:
    smd <file.smd> [--json]
    smd convert <input.pdf|input.md> [-o output.smd] [--title TITLE]

Examples:
    python -m structured_markdown transcript.smd
    python -m structured_markdown transcript.smd --json
    python -m structured_markdown convert report.pdf -o report.smd
    python -m structured_markdown convert notes.md -o notes.smd
"""

import json
import sys
from pathlib import Path

from .parser import parse_file, parse_smd, all_tags, tag_co_occurrence
from .parser import ParseError
from .converter import convert_file


def _serialize(doc):
    """Serialize a parsed document to a JSON-compatible dict."""
    items = []
    for entity in doc.entities:
        kind = getattr(entity, "kind", None)
        if kind == "block":
            items.append({
                "type": "block",
                "block_id": entity.block_id,
                "header": entity.header,
                "tags": entity.tags,
                "segments": [
                    {"type": s.type, "content": s.content}
                    for s in entity.segments
                ],
            })
        elif kind == "plate":
            items.append({
                "type": "plate",
                "plate_id": entity.plate_id,
                "plate_type": entity.plate_type,
                "header": entity.header,
                "segments": [
                    {"type": s.type, "content": s.content}
                    for s in entity.segments
                ],
            })
        else:  # document
            items.append({
                "type": "document",
                "header": entity.header,
                "blocks": _serialize(entity),
            })
    return items


def _handle_convert(args: list[str]) -> None:
    if not args:
        print(
            "Usage: smd convert <input.pdf|input.md> [-o output.smd] [--title TITLE]",
            file=sys.stderr,
        )
        sys.exit(1)

    input_path = Path(args[0])
    output_path: Path | None = None
    title: str | None = None

    i = 1
    while i < len(args):
        if args[i] in ("-o", "--output") and i + 1 < len(args):
            output_path = Path(args[i + 1])
            i += 2
        elif args[i] == "--title" and i + 1 < len(args):
            title = args[i + 1]
            i += 2
        else:
            i += 1

    smd_text = convert_file(input_path, output_path=output_path, title=title)
    if output_path is not None:
        print(f"Converted {input_path} -> {output_path}")
    else:
        print(smd_text)


def main():
    if len(sys.argv) < 2:
        print(
            "Usage: smd <file.smd> [--json]\n"
            "       smd convert <input.pdf|input.md> [-o output.smd] [--title TITLE]",
            file=sys.stderr,
        )
        sys.exit(1)

    if sys.argv[1] == "convert":
        _handle_convert(sys.argv[2:])
        return

    path = Path(sys.argv[1])
    as_json = "--json" in sys.argv

    if not path.exists():
        # Try reading from stdin
        text = sys.stdin.read()
        doc = parse_smd(text)
    else:
        doc = parse_file(path)

    if as_json:
        data = _serialize(doc)
        print(json.dumps(data, indent=2))
    else:
        print(f"Document: {path.name if path.exists() else '<stdin>'}")
        print(f"  Entities: {len(doc.entities)}")
        print(f"  Blocks:   {len(doc.blocks)}")
        print(f"  Plates:   {len(getattr(doc, 'plates', []))}")
        print(f"  Tags:     {all_tags(doc)}")
        print()

        for block in doc.blocks:
            tags = " ".join(f"#{t}" for t in block.tags[:5])
            more = " …" if len(block.tags) > 5 else ""
            sentiment = f" [{block.sentiment}]" if block.sentiment is not None else ""

            body_preview = block.body_text[:80].replace("\n", " ").strip()
            if len(block.body_text) > 80:
                body_preview += "…"

            print(f"  [{block.block_id}]{sentiment}  {tags}{more}")
            print(f"    {body_preview}")
            print()

        print(f"Tag co-occurrence matrix ({len(tag_co_occurrence(doc))} tags):")
        matrix = tag_co_occurrence(doc)
        for tag, neighbors in sorted(matrix.items()):
            top = sorted(neighbors.items(), key=lambda x: -x[1])[:3]
            if top:
                pairs = "  ".join(f"{t}({c})" for t, c in top)
                print(f"  {tag}: {pairs}")


if __name__ == "__main__":
    main()
