"""Disposable real server and cross-format fixtures for browser acceptance tests."""

import json
import tempfile
from pathlib import Path

import uvicorn
from docx import Document
from openpyxl import Workbook
from PIL import Image
from pptx import Presentation
from pypdf import PdfWriter

from docscope.api.app import create_app
from docscope.runtime.context import RuntimeContext

with tempfile.TemporaryDirectory(prefix="docscope-e2e-") as temporary:
    root = Path(temporary).resolve()
    folder = root / "Documents"
    folder.mkdir()
    incoming = root / "New implementation docs"
    incoming.mkdir()
    (incoming / "Implementation plan.md").write_text("# Implementation plan\nRead immediately.")
    (incoming / "Designs").mkdir()
    (folder / "Nested").mkdir()
    (folder / "Nested" / "Next.md").write_text(
        "# Next chapter\n\nFind this nested discussion of orbitals."
    )
    (folder / "Guide.md").write_text("""---
title: Guide
author: Team
---
# A clearer view of your documents

Read **important details**, then follow the [next chapter](Nested/Next.md).

## Getting started

- [x] Select a folder
- [ ] Review its documents

| Format | Experience | Editable |
| --- | --- | --- |
| Markdown | Read, search, and edit | Yes |
| PDF | Full page preview | No |
| Office | Local document conversion | No |

## Code and diagrams

```python
def greeting(name):
    return f"Hello, {name}!"
```

```mermaid
flowchart LR
  Folder --> Scan --> Read
  Read --> Edit --> Save
```

The formula $E=mc^2$ stays readable offline.

> Your original files remain on your machine.

A note with a footnote.[^note]

[^note]: Footnotes are rendered clearly.

![Local example](Example.png)
""")
    (folder / "Unsafe.md").write_text(
        '# Untrusted\n<script>window.pwned=1</script>\n<img src="https://evil.invalid/tracker" onerror="window.pwned=2">\n<a href="javascript:window.pwned=3">Bad link</a>'
    )
    (folder / "Code.py").write_text('def hello():\n    return "readable code"\n')
    (folder / "Data.json").write_text('{"nested":{"title":"Readable data"}}')
    (folder / "Table.csv").write_text('Name,Description\n"Hello","A comma, here"\n')
    (folder / "Page.html").write_text(
        "<h1>Safe HTML</h1><p>Readable content</p><script>parent.pwned=1</script>"
    )
    (folder / "Notebook.ipynb").write_text(
        json.dumps(
            {
                "cells": [
                    {"cell_type": "markdown", "source": ["# Notebook title"]},
                    {
                        "cell_type": "code",
                        "execution_count": 1,
                        "source": ['print("saved output")'],
                        "outputs": [{"text": ["saved output"]}],
                    },
                ]
            }
        )
    )
    image = Image.new("RGB", (640, 300), "#206f64")
    image.save(folder / "Example.png")
    image.save(
        folder / "Pages.tiff",
        save_all=True,
        append_images=[Image.new("RGB", (640, 300), "#aaaadd")],
    )
    (folder / "Vector.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="200"><rect width="400" height="200" fill="#206f64"/><text x="30" y="80" fill="white" font-size="30">Safe SVG</text><script>parent.pwned=1</script></svg>'
    )
    d = Document()
    d.add_heading("Office document", 0)
    d.add_paragraph("Readable paragraphs and table layout.")
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text = "First column"
    t.cell(1, 1).text = "42"
    d.save(folder / "Document.docx")
    wb = Workbook()
    ws = wb.active
    ws.title = "Overview"
    ws.append(["Item", "Value"])
    ws.append(["Amount", 1234.5])
    ws["B2"].number_format = "$#,##0.00"
    ws.append(["Formula", "=B2*2"])
    wb.create_sheet("Second")
    wb.save(folder / "Workbook.xlsx")
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[0])
    slide.shapes.title.text = "Readable slides"
    slide.placeholders[1].text = "Local preview"
    deck.save(folder / "Slides.pptx")
    pdf = PdfWriter()
    pdf.add_blank_page(width=612, height=792)
    pdf.write(folder / "Blank.pdf")
    app = create_app(root / "profile")
    app.state.runtime = RuntimeContext(root / "profile")
    source = app.state.runtime.documents.add_source(str(folder))
    manifest = Path(".build/e2e/session.json")
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(
        json.dumps(
            {
                "token": app.state.session.token,
                "csrf": app.state.session.csrf,
                "source": source,
                "folder": str(folder),
                "incoming": str(incoming),
                "profile": str(root / "profile"),
            }
        )
    )
    manifest.chmod(0o600)
    uvicorn.run(app, host="127.0.0.1", port=8776, log_level="warning", access_log=False)
