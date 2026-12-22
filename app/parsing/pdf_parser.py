from pathlib import Path

from temporalio import activity
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.config.settings import Settings
from app.schemas.pdf import PDFSection, ParsedPdf

_HEADINGS = {"title", "section_header"}
_SKIPPED = {"page_header", "page_footer"}
_ACCEPTED_STATUS = {"success", "partial_success"}
_PDF_HEADER = b"%PDF-"


class PdfParser:
    """Validate a PDF, then convert it with Docling"""
    def __init__(
        self, 
        *,
        max_pages: int,
        max_file_size_mb: int,
        do_ocr: bool,
        converter: object
    ) -> None:
        if max_pages < 1 or max_file_size_mb < 1:
            raise ValueError("max_pages and max_file_size_mb must be atleast 1")
        self.max_pages = max_pages
        self.max_bytes = max_file_size_mb * 1024 * 1024
        self.do_ocr = do_ocr
        self.converter = converter

    @classmethod
    def from_settings(cls, settings: Settings) -> "PdfParser":
        return cls(
            max_pages=settings.pdf_max_pages,
            max_file_size_mb=settings.pdf_max_file_size_mb,
            do_ocr=settings.pdf_do_ocr,
            converter=None,
        )

    def validate(self, pdf_path: Path) -> None:
        if not pdf_path.is_file():
            raise FileNotFoundError(f"PDF file was not found: {pdf_path}")

        size = pdf_path.stat().st_size
        if size <= 0:
            raise ValueError("PDF file size must be greater than 0")
        if size > self.max_bytes:
            raise ValueError(
                f"PDF file size {size} exceeds the maximum of {self.max_bytes} bytes"
            )

        with pdf_path.open("rb") as handle:
            header = handle.read(len(_PDF_HEADER))
        if header != _PDF_HEADER:
            raise ValueError("file is not a valid PDF")

        try:
            reader = PdfReader(pdf_path)
            pages = len(reader.pages)
        except (PdfReadError, OSError, ValueError) as exc:
            raise ValueError("file is not a valid PDF") from exc

        if pages < 1:
            raise ValueError("PDF must contain at least 1 page")
        if pages > self.max_pages:
            raise ValueError(
                f"PDF has {pages} pages, which exceeds the maximum of {self.max_pages}"
            )

    @activity.defn
    async def parse(self, pdf_path: str) -> ParsedPdf:
        path = Path(pdf_path)
        self.validate(path)

        converter = self._open_converter()
        result = converter.convert(path, raises_on_error=False)

        status = getattr(result, "status", None)
        status_value = str(getattr(status, "value", status) or "").strip().lower()
        if status_value not in _ACCEPTED_STATUS:
            raise ValueError("docling has failed to parse")

        document = getattr(result, "document", None)
        sections: list[PDFSection] = []
        if callable(getattr(document, "iterate_items", None)):
            sections = _sections_in_reading_order(document)

        raw_text = ""
        export_to_markdown = getattr(document, "export_to_markdown", None)
        if callable(export_to_markdown):
            raw_text = str(export_to_markdown() or "").strip()

        return ParsedPdf(sections=sections, raw_text=raw_text, source=str(path))

    def _open_converter(self) -> object:
        if self.converter is None:
            self.converter = _build_docling_converter(self.do_ocr)
        return self.converter


def _page_number(item: object) -> int | None:
    prov = getattr(item, "prov", None)
    if not prov:
        return None

    page_number = getattr(prov[0], "page_no", None)
    if isinstance(page_number, int) and not isinstance(page_number, bool):
        return page_number
    return None


def _label(element: object) -> str:
    label = getattr(element, "label", None)
    if label is None:
        return ""

    value = getattr(label, "value", label)
    return str(value).strip().lower()


def _figure_text(item: object, document: object) -> str:
    caption = ""
    extract_caption = getattr(item, "caption_text", None)
    if callable(extract_caption):
        raw_caption = extract_caption(document)
        if raw_caption:
            caption = str(raw_caption).strip()

    page = _page_number(item)
    is_image = _label(item) in {"picture", "image"}

    if caption and page is not None:
        return f"figure (page {page}): {caption}"
    if caption:
        return f"figure: {caption}"
    if is_image and page is not None:
        return f"figure on page {page}"
    if is_image:
        return "figure"
    return ""


def _table_markdown(item: object, document: object) -> str:
    export_to_markdown = getattr(item, "export_to_markdown", None)
    if not callable(export_to_markdown):
        return ""

    markdown = export_to_markdown(document)
    if markdown is None:
        return ""
    return str(markdown).strip()


def _item_text(item: object) -> str:
    text = getattr(item, "text", None)
    if text is None:
        return ""
    return str(text).strip()


def _sections_in_reading_order(document: object) -> list[PDFSection]:
    sections: list[PDFSection] = []
    title = ""
    parts: list[str] = [] # parts is the content of the section

    def flush() -> None:
        if title or parts:
            sections.append(PDFSection(title=title, content="\n\n".join(parts)))

    for item, _level in document.iterate_items():
        label = _label(item)
        if label in _SKIPPED:
            continue

        if label in _HEADINGS:
            flush()
            title = _item_text(item)
            parts = []
            continue

        if label == "table":
            chunk = _table_markdown(item, document)
        elif label == "picture":
            chunk = _figure_text(item, document)
        else:
            chunk = _item_text(item)

        if chunk:
            parts.append(chunk)

    flush()
    return sections


def _build_docling_converter(do_ocr: bool) -> object:
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions, TableStructureOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    pipeline_options = PdfPipelineOptions(
        do_ocr=do_ocr,
        do_table_structure=True,
        generate_picture_images=True,
        table_structure_options=TableStructureOptions(do_cell_matching=True),
    )
    return DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options),
        }
    )





