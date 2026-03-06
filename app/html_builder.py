from __future__ import annotations

from html import escape
from typing import List

from app.ocr_pipeline import PageResult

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
h1, h2, h3 {{ color: #333; }}
h2 {{ border-bottom: 1px solid #ddd; padding-bottom: 0.3rem; margin-top: 1.5rem; }}
figure {{ text-align: center; margin: 1rem 0; padding: 1rem; background: #f9f9f9; border: 1px dashed #ccc; border-radius: 4px; }}
figcaption {{ font-style: italic; color: #666; }}
blockquote {{ border-left: 3px solid #ddd; padding-left: 1rem; margin: 1rem 0; color: #555; }}
code {{ background: #f5f5f5; padding: 0.15rem 0.3rem; border-radius: 3px; font-size: 0.9em; }}
pre {{ background: #f5f5f5; padding: 1rem; border-radius: 4px; overflow-x: auto; }}
</style>
</head>
<body>
{body}
</body>
</html>"""


def build_full_html(
    pages: List[PageResult],
    title: str = "OCR Result",
    output_format: str = "html",
) -> str:
    sections: List[str] = []
    for page in pages:
        content = page.html if output_format == "html" else page.markdown
        sections.append(
            f'<section class="page" data-page="{page.page_number}">\n{content}\n</section>'
        )
    body = "\n\n".join(sections)
    return _FULL_HTML_TEMPLATE.format(title=escape(title), body=body)
