"""Extract searchable content while retaining original bytes for the reader."""

import csv
import json
import zipfile
from io import BytesIO, StringIO
from pathlib import Path

from bs4 import BeautifulSoup
from defusedxml import ElementTree

from ..runtime.files import DocumentError, decode_text
from .formats import FormatSpec
from .numbers import formatted


def check_container(data: bytes) -> None:
    if not data.startswith(b"PK"):
        return
    with zipfile.ZipFile(BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 20000 or sum(entry.file_size for entry in entries) > 1024**3:
            raise DocumentError(
                "too_large", "The document expands beyond the container limit.", 413
            )
        if any(entry.flag_bits & 1 for entry in entries):
            raise DocumentError("locked", "This document is encrypted. Open an unlocked copy.", 422)


def spreadsheet(
    data: bytes, suffix: str, sheet: int = 0, offset: int = 0, limit: int = 200
) -> dict:
    """Read stored spreadsheet values; never evaluate formulas or external links."""
    check_container(data)
    if suffix == ".xlsx":
        from openpyxl import load_workbook

        values = load_workbook(BytesIO(data), data_only=True, read_only=True, keep_links=False)
        formulas = load_workbook(BytesIO(data), data_only=False, read_only=True, keep_links=False)
        try:
            if len(values.worksheets) > 100:
                raise DocumentError("too_large", "The workbook has more than 100 sheets.", 413)
            if not 0 <= sheet < len(values.worksheets):
                raise DocumentError("invalid_sheet", "This sheet does not exist.", 404)
            ws, source = values.worksheets[sheet], formulas.worksheets[sheet]
            if ws.max_row * ws.max_column > 1_000_000:
                raise DocumentError("too_large", "The sheet exceeds one million cells.", 413)
            rows = []
            for row, raw in zip(
                ws.iter_rows(min_row=offset + 1, max_row=min(ws.max_row, offset + limit)),
                source.iter_rows(min_row=offset + 1, max_row=min(ws.max_row, offset + limit)),
                strict=True,
            ):
                rows.append(
                    [
                        {
                            "value": formatted(cell.value, cell.number_format),
                            "stored_value": "" if cell.value is None else str(cell.value),
                            "formula": str(original.value) if original.data_type == "f" else None,
                            "number_format": cell.number_format,
                            "missing_result": original.data_type == "f" and cell.value is None,
                        }
                        for cell, original in zip(row, raw, strict=True)
                    ]
                )
            # Merge information is read from XML without loading an editable workbook.
            from openpyxl.utils.cell import range_boundaries

            with zipfile.ZipFile(BytesIO(data)) as archive:
                root = ElementTree.fromstring(archive.read("xl/workbook.xml"))
                ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
                rid = root.find(f"{ns}sheets")[sheet].get(
                    "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
                )
                relationships = ElementTree.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
                target = next(item.get("Target") for item in relationships if item.get("Id") == rid)
                target = target.lstrip("/") if target.startswith("/") else "xl/" + target
                sheet_xml = ElementTree.fromstring(archive.read(target))
                merges = [
                    list(range_boundaries(item.get("ref")))
                    for item in sheet_xml.findall(f"{ns}mergeCells/{ns}mergeCell")
                ]
            return {
                "sheets": values.sheetnames,
                "sheet": sheet,
                "rows": rows,
                "merges": merges,
                "total_rows": ws.max_row,
                "total_columns": ws.max_column,
                "offset": offset,
            }
        finally:
            values.close()
            formulas.close()
    if suffix == ".xls":
        import xlrd

        workbook = xlrd.open_workbook(file_contents=data, on_demand=True, formatting_info=True)
        try:
            if workbook.nsheets > 100 or not 0 <= sheet < workbook.nsheets:
                raise DocumentError("invalid_sheet", "The requested sheet is not available.", 422)
            ws = workbook.sheet_by_index(sheet)
            if ws.nrows * ws.ncols > 1_000_000:
                raise DocumentError("too_large", "The sheet exceeds one million cells.", 413)

            def cell_value(r, c):
                cell = ws.cell(r, c)
                value = cell.value
                if cell.ctype == xlrd.XL_CELL_DATE:
                    value = xlrd.xldate_as_datetime(value, workbook.datemode)
                pattern = workbook.format_map[
                    workbook.xf_list[ws.cell_xf_index(r, c)].format_key
                ].format_str
                return {"value": formatted(value, pattern), "number_format": pattern}

            rows = [
                [cell_value(r, c) for c in range(ws.ncols)]
                for r in range(offset, min(offset + limit, ws.nrows))
            ]
            return {
                "sheets": workbook.sheet_names(),
                "sheet": sheet,
                "rows": rows,
                "total_rows": ws.nrows,
                "total_columns": ws.ncols,
                "offset": offset,
                "warnings": [
                    "Legacy workbook values are stored results; formula source is unavailable."
                ],
            }
        finally:
            workbook.release_resources()
    if suffix == ".ods":
        ns = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
        with zipfile.ZipFile(BytesIO(data)) as archive:
            tree = ElementTree.fromstring(archive.read("content.xml"))
        sheets = tree.findall(f".//{ns}table")
        if len(sheets) > 100 or not 0 <= sheet < len(sheets):
            raise DocumentError("invalid_sheet", "The requested sheet is not available.", 422)
        rows, total, columns = [], 0, 0
        pending_rows = 0
        for row in sheets[sheet].findall(f"{ns}table-row"):
            repeat = int(row.get(f"{ns}number-rows-repeated", "1"))
            cells = []
            pending_columns = 0
            for cell in row:
                count = int(cell.get(f"{ns}number-columns-repeated", "1"))
                value = " ".join(cell.itertext()).strip()
                formula = cell.get(f"{ns}formula")
                if not value and not formula:
                    pending_columns += count
                    continue
                if count < 1 or len(cells) + pending_columns + count > 10000:
                    raise DocumentError("too_large", "The sheet has too many columns.", 413)
                cells.extend([{"value": "", "formula": None}] * pending_columns)
                pending_columns = 0
                cells.extend(
                    [
                        {
                            "value": value,
                            "formula": formula,
                        }
                    ]
                    * count
                )
            # ODS writers describe trailing blank rows/columns with huge repeats.
            # Count only through the last populated cell, without expanding padding.
            if not cells:
                pending_rows += repeat
                continue
            if repeat < 1 or (total + pending_rows + repeat) * max(columns, len(cells)) > 1_000_000:
                raise DocumentError("too_large", "The sheet exceeds one million cells.", 413)
            for _ in range(max(offset, total), min(offset + limit, total + pending_rows)):
                rows.append([])
            total += pending_rows
            pending_rows = 0
            for _ in range(max(offset, total), min(offset + limit, total + repeat)):
                rows.append(cells)
            total += repeat
            columns = max(columns, len(cells))
        return {
            "sheets": [s.get(f"{ns}name", "Sheet") for s in sheets],
            "sheet": sheet,
            "rows": rows,
            "total_rows": total,
            "total_columns": columns,
            "offset": offset,
        }
    raise DocumentError("unsupported", "This workbook format is not supported.", 415)


def extract(data: bytes, path: Path, spec: FormatSpec) -> tuple[str, dict]:
    """Return text and format metadata, never a replacement for the original."""
    suffix = path.suffix.lower()
    meta = {"renderer": spec.renderer, "format_id": spec.id, "warnings": []}
    if len(data) > spec.max_bytes:
        raise DocumentError("too_large", "The file exceeds this format's size limit.", 413)
    if spec.renderer in {"markdown", "text", "code", "structured", "html", "notebook", "table"}:
        text, encoding = decode_text(data)
        meta.update(encoding)
        if spec.renderer == "html":
            soup = BeautifulSoup(text, "html.parser")
            for tag in soup(["script", "style"]):
                tag.decompose()
            return soup.get_text(" ", strip=True), meta
        if spec.renderer == "notebook":
            notebook = json.loads(text)
            parts = []
            for cell in notebook.get("cells", []):
                parts.append("".join(cell.get("source", [])))
                for output in cell.get("outputs", []):
                    parts.append(
                        "".join(output.get("text", output.get("data", {}).get("text/plain", [])))
                    )
            return "\n".join(parts), meta
        if suffix == ".mdx":
            meta["warnings"].append("MDX is shown as source; JSX is never executed.")
        return text, meta
    check_container(data)
    if spec.renderer == "pdf":
        from pypdf import PdfReader

        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise DocumentError("locked", "This PDF is locked. Open an unlocked copy.", 422)
        if len(reader.pages) > 1000:
            raise DocumentError("too_large", "The PDF exceeds 1,000 pages.", 413)
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        meta["page_count"] = len(reader.pages)
        if not text.strip():
            meta["warnings"].append(
                "Image-only PDF: pages are viewable, but text search needs OCR."
            )
        return text, meta
    if spec.renderer == "image":
        if suffix == ".svg":
            root = ElementTree.fromstring(data)
            return " ".join(root.itertext()), meta
        from PIL import Image

        with Image.open(BytesIO(data)) as image:
            if image.width * image.height > 100_000_000 or getattr(image, "n_frames", 1) > 200:
                raise DocumentError("too_large", "This image exceeds the pixel/page limit.", 413)
            meta.update(
                width=image.width, height=image.height, page_count=getattr(image, "n_frames", 1)
            )
            image.verify()
        return "", meta
    if spec.renderer == "spreadsheet":
        # Batch through every sheet so search is not limited to the initial preview.
        initial = spreadsheet(data, suffix)
        parts = []
        for number, name in enumerate(initial["sheets"]):
            info = spreadsheet(data, suffix, number, 0, 1_000_000)
            parts.append(name)
            parts.extend("\t".join(cell["value"] for cell in row) for row in info["rows"])
        meta["sheets"] = initial["sheets"]
        return "\n".join(parts), meta
    if suffix == ".docx":
        from docx import Document

        document = Document(BytesIO(data))
        parts = [p.text for p in document.paragraphs]
        parts.extend(
            "\t".join(cell.text for cell in row.cells)
            for table in document.tables
            for row in table.rows
        )
        return "\n".join(parts), meta
    if suffix == ".pptx":
        from pptx import Presentation

        presentation = Presentation(BytesIO(data))
        if len(presentation.slides) > 500:
            raise DocumentError("too_large", "The presentation exceeds 500 slides.", 413)
        parts, notes = [], []
        for slide in presentation.slides:
            parts.extend(shape.text for shape in slide.shapes if shape.has_text_frame)
            note = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
            notes.append(note)
            parts.append(note)
        meta.update(page_count=len(presentation.slides), notes=notes)
        return "\n".join(parts), meta
    if suffix in {".odt", ".odp"}:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            root = ElementTree.fromstring(archive.read("content.xml"))
        return " ".join(root.itertext()), meta
    # Legacy Office extraction is completed by the isolated conversion adapter.
    meta["warnings"].append("Text extraction is pending Office conversion.")
    return "", meta


def table_preview(data: bytes, suffix: str, offset: int, limit: int = 200) -> dict:
    text, _ = decode_text(data)
    csv.field_size_limit(10 * 1024**2)
    reader = csv.reader(StringIO(text, newline=""), delimiter="\t" if suffix == ".tsv" else ",")
    rows, total = [], 0
    for number, row in enumerate(reader):
        total += 1
        if offset <= number < offset + limit:
            rows.append(row)
    return {"rows": rows, "total_rows": total, "offset": offset}
