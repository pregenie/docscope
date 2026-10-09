"""Format and corruption fixtures exercised against the actual reader adapters."""

import subprocess
from io import BytesIO
from pathlib import Path

import pytest
from docx import Document
from openpyxl import Workbook
from PIL import Image
from pptx import Presentation
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError

from docscope.rendering.extract import extract, spreadsheet, table_preview
from docscope.rendering.formats import detect
from docscope.rendering.office import convert, converter_path
from docscope.rendering.svg import sanitize_svg
from docscope.runtime.files import DocumentError
from docscope.runtime.paths import prepare_profile


@pytest.mark.parametrize(
    "name,content",
    [
        ("guide.md", "# Heading\n\nA table | value"),
        ("README", "Development documentation"),
        ("sample.txt", "Readable Unicode café 中文"),
        ("page.html", "<h1>Readable HTML</h1><script>inert()</script>"),
        ("data.json", '{"title":"Readable"}'),
        ("data.yaml", "title: Readable"),
        ("data.xml", "<title>Readable</title>"),
        ("table.csv", "Title,Value\nReadable,42"),
        ("table.tsv", "Title\tValue\nReadable\t42"),
        ("code.py", "def readable():\n    return 42"),
        ("component.mdx", "export const X = () => <div>Readable</div>"),
        ("example.ipynb", '{"cells":[{"cell_type":"code","source":["Readable"],"outputs":[]}]}'),
    ],
)
def test_text_family_fixtures(name, content):
    text, metadata = extract(content.encode(), Path(name), detect(Path(name)))
    assert text and metadata["format_id"]
    if name.endswith("html"):
        assert "inert" not in text
    if name.endswith("mdx"):
        assert metadata["warnings"]


@pytest.mark.parametrize(
    "suffix,format",
    [
        (".png", "PNG"),
        (".jpg", "JPEG"),
        (".gif", "GIF"),
        (".webp", "WEBP"),
        (".bmp", "BMP"),
        (".tif", "TIFF"),
    ],
)
def test_image_families_preserve_original_data(suffix, format):
    stream = BytesIO()
    Image.new("RGB", (40, 20), "blue").save(stream, format=format)
    data = stream.getvalue()
    text, metadata = extract(data, Path("image" + suffix), detect(Path("image" + suffix)))
    assert (metadata["width"], metadata["height"]) == (40, 20)
    assert stream.getvalue() == data


def test_svg_removes_execution_and_external_resources():
    value = sanitize_svg(
        b'<svg xmlns="http://www.w3.org/2000/svg"><style>.safe{fill:red}.bad{fill:url(https://external.test/a)}</style><script>alert(1)</script><foreignObject><p>active</p></foreignObject><image href="https://external.test/b" onload="run()"/><rect class="safe" width="20" height="10"/></svg>'
    )
    assert b"script" not in value and b"foreignObject" not in value and b"onload" not in value
    assert b"https:" not in value and b"fill:red" in value


def test_pdf_locked_scanned_corrupt():
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(300, 300)
    writer.write(output)
    text, metadata = extract(output.getvalue(), Path("scanned.pdf"), detect(Path("scanned.pdf")))
    assert text == "" and metadata["page_count"] == 1 and metadata["warnings"]
    encrypted = BytesIO()
    writer.encrypt("secret")
    writer.write(encrypted)
    with pytest.raises(DocumentError, match="locked"):
        extract(encrypted.getvalue(), Path("locked.pdf"), detect(Path("locked.pdf")))
    with pytest.raises(PdfReadError):
        extract(b"%PDF-broken", Path("corrupt.pdf"), detect(Path("corrupt.pdf")))


def test_spreadsheet_keeps_saved_formula_and_formatted_values():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Amount", 1234.5])
    sheet["B1"].number_format = "$#,##0.00"
    sheet["B2"] = "=B1*2"
    sheet.merge_cells("A3:C3")
    sheet["A3"] = "Merged title"
    output = BytesIO()
    workbook.save(output)
    result = spreadsheet(output.getvalue(), ".xlsx")
    assert result["rows"][0][1]["value"] == "$1,234.50"
    assert result["rows"][1][1]["formula"] == "=B1*2" and result["rows"][1][1]["missing_result"]
    assert result["merges"] == [[1, 3, 3, 3]]


def test_csv_quotes_multiline_and_page_boundaries():
    result = table_preview(b'Name,Value\n"Comma, name","First\nSecond"\nFinal,42\n', ".csv", 1, 1)
    assert result["rows"] == [["Comma, name", "First\nSecond"]] and result["total_rows"] == 3


@pytest.fixture(scope="module")
def office_fixtures(tmp_path_factory):
    executable = converter_path()
    if not executable:
        pytest.skip("Bundled Office runtime is required; run scripts/fetch-office.py")
    root = tmp_path_factory.mktemp("office-formats")
    doc = Document()
    doc.add_heading("Reference document", 0)
    doc.add_paragraph("Readable paragraphs.")
    doc.save(root / "reference.docx")
    book = Workbook()
    book.active.append(["Reference cell", 42])
    book.save(root / "reference.xlsx")
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[0])
    slide.shapes.title.text = "Reference slide"
    deck.save(root / "reference.pptx")
    for source, extension in [
        ("docx", "doc"),
        ("docx", "odt"),
        ("docx", "rtf"),
        ("xlsx", "xls"),
        ("xlsx", "ods"),
        ("pptx", "ppt"),
        ("pptx", "odp"),
    ]:
        subprocess.run(
            [
                str(executable),
                f'-env:UserInstallation={(root/"generator-profile").as_uri()}',
                "--headless",
                "--convert-to",
                extension,
                "--outdir",
                str(root),
                str(root / f"reference.{source}"),
            ],
            capture_output=True,
            check=True,
            timeout=45,
        )
        assert (root / f"reference.{extension}").is_file()
    return root


@pytest.mark.parametrize(
    "suffix", ["docx", "doc", "odt", "rtf", "xlsx", "xls", "ods", "pptx", "ppt", "odp"]
)
def test_all_office_extensions_convert_locally(office_fixtures, tmp_path, suffix):
    original = (office_fixtures / f"reference.{suffix}").read_bytes()
    prepare_profile(tmp_path)
    text, metadata = extract(
        original, Path("reference." + suffix), detect(Path("reference." + suffix))
    )
    converted = convert(original, "." + suffix, tmp_path)
    pdf = PdfReader(converted)
    assert len(pdf.pages) >= 1
    assert "Reference" in "".join(page.extract_text() or "" for page in pdf.pages)
    assert (office_fixtures / f"reference.{suffix}").read_bytes() == original
    if suffix in {"xlsx", "xls", "ods"}:
        assert "Reference cell" in text
