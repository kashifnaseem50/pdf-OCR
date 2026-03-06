from __future__ import annotations

from html import escape
from typing import List, Optional

from app.ocr_pipeline import LayoutBlock, PageResult, TableData

_FULL_HTML_TEMPLATE = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>
body {{ font-family: system-ui, -apple-system, sans-serif; max-width: 900px; margin: 0 auto; padding: 2rem; line-height: 1.6; color: #222; }}
.page {{ margin-bottom: 3rem; padding-bottom: 2rem; border-bottom: 2px solid #eee; }}
table {{ border-collapse: collapse; width: 100%; margin: 1rem 0; }}
th, td {{ border: 1px solid #ccc; padding: .5rem .75rem; text-align: left; vertical-align: top; }}
th {{ background: #f5f5f5; font-weight: 600; }}
.formula {{ font-family: 'Courier New', monospace; margin: 1rem 0; padding: .75rem; background: #f9f9f9; border-left: 3px solid #888; white-space: pre-wrap; }}
.footnote {{ font-size: .9em; color: #555; border-left: 3px solid #ddd; padding-left: 1rem; margin: 1rem 0; }}
header {{ color: #888; font-size: .85em; margin-bottom: 1rem; }}
footer {{ color: #888; font-size: .85em; margin-top: 1rem; }}
figure {{ text-align: center; margin: 1rem 0; padding: 1rem; background: #f9f9f9; border: 1px dashed #ccc; border-radius: 4px; }}
figcaption {{ font-style: italic; color: #666; }}
nav.toc {{ background: #f9f9f9; padding: 1rem; margin: 1rem 0; border-radius: 4px; }}
.form {{ background: #fffbe6; padding: 1rem; margin: 1rem 0; border: 1px solid #e6d85e; border-radius: 4px; }}
</style>
</head>
<body>
{body}
</body>
</html>"""


def build_full_html(
    pages: List[PageResult],
    title: str = "OCR Result",
) -> str:
    sections: List[str] = []
    for page in pages:
        page_html = build_page_html(page)
        sections.append(
            f'<section class="page" data-page="{page.page_number}">\n{page_html}\n</section>'
        )
    body = "\n\n".join(sections)
    return _FULL_HTML_TEMPLATE.format(title=escape(title), body=body)


def build_page_html(page: PageResult) -> str:
    parts: List[str] = []
    blocks = page.blocks
    i = 0

    while i < len(blocks):
        block = blocks[i]

        if block.label == "List-item":
            items: List[str] = []
            while i < len(blocks) and blocks[i].label == "List-item":
                items.append(f"  <li>{_text(blocks[i].text)}</li>")
                i += 1
            parts.append("<ul>\n" + "\n".join(items) + "\n</ul>")
            continue

        parts.append(_block_to_html(block))
        i += 1

    return "\n".join(parts)


def _block_to_html(block: LayoutBlock) -> str:
    label = block.label

    if label == "Section-header":
        return f"<h2>{_text(block.text)}</h2>"
    if label == "Text":
        return _paragraphs(block.text)
    if label == "Table":
        return _table_html(block.table_data)
    if label == "Formula":
        return f'<div class="formula">{_text(block.text)}</div>'
    if label in ("Picture", "Figure"):
        return '<figure><figcaption>[Image region]</figcaption></figure>'
    if label == "Caption":
        return f"<figcaption>{_text(block.text)}</figcaption>"
    if label == "Page-header":
        return f"<header>{_text(block.text)}</header>"
    if label == "Page-footer":
        return f"<footer>{_text(block.text)}</footer>"
    if label == "Footnote":
        return f'<aside class="footnote">{_text(block.text)}</aside>'
    if label == "Table-of-contents":
        return f'<nav class="toc">{_text(block.text)}</nav>'
    if label == "Form":
        return f'<div class="form">{_text(block.text)}</div>'
    if label in ("Handwriting", "Text-inline-math"):
        return _paragraphs(block.text)

    if block.text.strip():
        return _paragraphs(block.text)
    return ""


# ------------------------------------------------------------------
# Table helpers
# ------------------------------------------------------------------

def _table_html(data: Optional[TableData]) -> str:
    if not data or not data.cells:
        return "<table></table>"

    rows_map: dict[int, list] = {}
    for cell in data.cells:
        rows_map.setdefault(cell.row_id, []).append(cell)

    sorted_row_ids = sorted(rows_map)

    def _is_header_row(rid: int) -> bool:
        return any(getattr(c, "is_header", False) for c in rows_map[rid])

    def _render_row(rid: int) -> str:
        cells = sorted(
            rows_map[rid],
            key=lambda c: c.col_id if c.col_id is not None else 0,
        )
        is_hdr = _is_header_row(rid)
        out = "  <tr>\n"
        for cell in cells:
            text = " ".join(tl["text"] for tl in (cell.text_lines or []))
            tag = "th" if is_hdr else "td"
            attrs = ""
            colspan = getattr(cell, "colspan", 1) or 1
            rowspan = getattr(cell, "rowspan", 1) or 1
            if colspan > 1:
                attrs += f' colspan="{colspan}"'
            if rowspan > 1:
                attrs += f' rowspan="{rowspan}"'
            out += f"    <{tag}{attrs}>{escape(text)}</{tag}>\n"
        out += "  </tr>\n"
        return out

    header_ids = [r for r in sorted_row_ids if _is_header_row(r)]
    body_ids = [r for r in sorted_row_ids if not _is_header_row(r)]

    html = "<table>\n"
    if header_ids:
        html += "<thead>\n"
        for rid in header_ids:
            html += _render_row(rid)
        html += "</thead>\n"
    html += "<tbody>\n"
    for rid in body_ids:
        html += _render_row(rid)
    html += "</tbody>\n</table>"
    return html


# ------------------------------------------------------------------
# Text helpers
# ------------------------------------------------------------------

def _text(raw: str) -> str:
    return escape(raw)


def _paragraphs(raw: str) -> str:
    lines = [l.strip() for l in raw.split("\n") if l.strip()]
    if not lines:
        return ""
    if len(lines) == 1:
        return f"<p>{escape(lines[0])}</p>"
    return "\n".join(f"<p>{escape(l)}</p>" for l in lines)
