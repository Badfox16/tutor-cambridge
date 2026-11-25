"""docs/apresentacao/apresentacao.md -> apresentacao.pdf (Markdown + WeasyPrint).

    python3 scripts/report_charts.py && python3 scripts/build_pdf.py

Uses the system Python (markdown + weasyprint); the harness itself stays stdlib-only.
"""

from pathlib import Path

import markdown
from weasyprint import HTML

DIR = Path(__file__).resolve().parent.parent / "docs" / "apresentacao"

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm;
        @bottom-right { content: counter(page); font-size: 8pt; color: #666; } }
body { font-family: 'DejaVu Sans', sans-serif; font-size: 9.6pt; line-height: 1.45; color: #191919; }
h1 { font-size: 21pt; margin: 0 0 4pt; }
h2 { font-size: 14pt; margin: 18pt 0 6pt; padding-bottom: 3pt; border-bottom: 1px solid #e6e6e6;
     break-after: avoid; }
h2.page { break-before: page; }
h3 { font-size: 11pt; margin: 12pt 0 4pt; break-after: avoid; }
p, li { orphans: 3; widows: 3; }
img { width: 100%; margin: 6pt 0 2pt; break-inside: avoid; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0; font-size: 8.6pt; break-inside: avoid; }
th, td { border-bottom: 1px solid #e6e6e6; padding: 3pt 5pt; text-align: left; vertical-align: top; }
th { color: #666; font-weight: 600; }
code { font-family: 'DejaVu Sans Mono', monospace; font-size: 8.4pt; background: #f5f5f5;
       padding: 0 2pt; border-radius: 2pt; }
pre { background: #f5f5f5; padding: 6pt 8pt; border-radius: 3pt; font-size: 8pt;
      white-space: pre-wrap; break-inside: avoid; }
pre code { background: none; padding: 0; }
blockquote { margin: 8pt 0; padding: 4pt 10pt; border-left: 3px solid #257de0; color: #333;
             background: #f7faff; }
.sub { color: #666; font-size: 10.5pt; margin-bottom: 14pt; }
"""


def main():
    md = (DIR / "apresentacao.md").read_text(encoding="utf-8")
    body = markdown.markdown(md, extensions=["tables", "fenced_code", "attr_list", "md_in_html"])
    html = f"<!doctype html><html lang='pt'><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"
    HTML(string=html, base_url=str(DIR)).write_pdf(DIR / "apresentacao.pdf")
    print(DIR / "apresentacao.pdf")


if __name__ == "__main__":
    main()
