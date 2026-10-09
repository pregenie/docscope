"""One capability registry shared by scanning, API and reader selection."""

from dataclasses import asdict, dataclass
from pathlib import Path

from ..core.models import DocumentFormat


@dataclass(frozen=True)
class FormatSpec:
    id: str
    label: str
    extensions: tuple[str, ...]
    format: DocumentFormat
    renderer: str
    editable: bool = False
    max_bytes: int = 10 * 1024 * 1024


FORMATS = (
    FormatSpec(
        "F01", "Markdown", (".md", ".markdown", ".mkd"), DocumentFormat.MARKDOWN, "markdown", True
    ),
    FormatSpec(
        "F02", "Text", (".txt", ".text", ".log", ".rst", ".adoc"), DocumentFormat.TEXT, "text"
    ),
    FormatSpec("F03", "HTML", (".html", ".htm", ".xhtml"), DocumentFormat.HTML, "html"),
    FormatSpec(
        "F04",
        "Structured data",
        (".json", ".jsonl", ".geojson", ".yaml", ".yml", ".xml"),
        DocumentFormat.TEXT,
        "structured",
    ),
    FormatSpec("F05", "Delimited table", (".csv", ".tsv"), DocumentFormat.TEXT, "table"),
    FormatSpec(
        "F06",
        "Code",
        (
            ".py",
            ".pyw",
            ".pyi",
            ".js",
            ".mjs",
            ".cjs",
            ".jsx",
            ".ts",
            ".tsx",
            ".go",
            ".rs",
            ".java",
            ".c",
            ".h",
            ".cpp",
            ".hpp",
            ".cs",
            ".css",
            ".scss",
            ".sh",
            ".bash",
            ".zsh",
            ".ps1",
            ".sql",
            ".toml",
            ".ini",
            ".cfg",
            ".mdx",
        ),
        DocumentFormat.CODE,
        "code",
    ),
    FormatSpec("F07", "Notebook", (".ipynb",), DocumentFormat.NOTEBOOK, "notebook"),
    FormatSpec("F08", "PDF", (".pdf",), DocumentFormat.PDF, "pdf", max_bytes=100 * 1024 * 1024),
    FormatSpec(
        "F09",
        "Office document",
        (".docx", ".doc", ".odt", ".rtf"),
        DocumentFormat.OFFICE,
        "office",
        max_bytes=100 * 1024 * 1024,
    ),
    FormatSpec(
        "F10",
        "Spreadsheet",
        (".xlsx", ".xls", ".ods"),
        DocumentFormat.OFFICE,
        "spreadsheet",
        max_bytes=100 * 1024 * 1024,
    ),
    FormatSpec(
        "F11",
        "Presentation",
        (".pptx", ".ppt", ".odp"),
        DocumentFormat.OFFICE,
        "office",
        max_bytes=100 * 1024 * 1024,
    ),
    FormatSpec(
        "F12",
        "Image",
        (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".svg"),
        DocumentFormat.IMAGE,
        "image",
        max_bytes=100 * 1024 * 1024,
    ),
)


def detect(path: Path) -> FormatSpec | None:
    suffix = path.suffix.lower()
    if path.name.lower() in {"readme", "license", "licence", "changelog", "authors", "notice"}:
        return FORMATS[1]
    if path.name.lower() in ("dockerfile", "makefile"):
        return FORMATS[5]
    return next((item for item in FORMATS if suffix in item.extensions), None)


def capabilities() -> list[dict]:
    return [{**asdict(item), "format": item.format.value} for item in FORMATS]
