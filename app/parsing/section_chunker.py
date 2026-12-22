from chonkie import MarkdownChef, RecursiveChunker, RecursiveLevel, RecursiveRules, TableChunker, OverlapRefinery
from langchain_core.documents import Document
from temporalio import activity


from app.config.settings import Settings
from app.schemas.pdf import PDFSection



_WHOLE_SECTION_WORD_COUNT = 800
_RULES = RecursiveRules(
    levels=[
        RecursiveLevel(delimiters=["\n\n", "\n"]), # paragraph breaks and new lines
        RecursiveLevel(delimiters=[". ", "! ", "?"]), # sentence breaks
        RecursiveLevel(whitespace=True), # whitespace only 
        RecursiveLevel() # hard tokens
    ]
)

class SectionChunker:
    """Keep each section intact unless it is too long to store as one chunk."""

    def __init__(self, *, chunk_size: int, overlap: int) -> None:
        if chunk_size < 1 or overlap < 1:
            raise ValueError("chunk_size and overlap must be greater than 0")
        
        if overlap >= chunk_size:
            raise ValueError("overlap must be less than chunk_size")

        
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.chef = MarkdownChef(tokenizer="word")
        self.text = RecursiveChunker(
            tokenizer="word",
            chunk_size=chunk_size,
            rules=_RULES
        )
        self.table = TableChunker(
            tokenizer="word",
            chunk_size=chunk_size
        )
        self.overlap = OverlapRefinery(
            tokenizer="word",
            context_size=overlap,
            method="prefix",
            merge=False, 
            inplace=False
        )

    @classmethod
    def from_settings(cls, settings: Settings) -> "SectionChunker":
        # we can call the object creation like: SectionChunker.from_settings(settings)
        return cls(
            chunk_size=settings.chunk_size_words,
            overlap=settings.chunk_overlap_words
        )

    def _split_table(self, table: str) -> list[str]:
        collapsed = _collapse_padding(table)
        return [chunk.text.strip() for chunk in self.table.chunk(collapsed) if chunk.text.strip()]

    def _split_text(self, text: str) -> list[str]:
        collapsed = _collapse_padding(text)
        if not collapsed:
            return []
        if _word_count(collapsed) <= self.chunk_size:
            return [collapsed]

        chunks = self.overlap.refine(self.text.chunk(collapsed))
        parts: list[str] = []
        for chunk in chunks:
            piece = chunk.text
            context = getattr(chunk, "context", None)
            if context:
                piece = f"{context} {piece}"
            parts.append(piece.strip())
        return parts

    def _split(self, content: str) -> list[str]:
        parsed = self.chef.parse(content)
        blocks = [(chunk.start_index, False, chunk.text) for chunk in parsed.chunks]
        blocks.extend(
            (table.start_index, True, table.content) for table in parsed.tables
        )
        blocks.sort(key=lambda block: block[0])

        parts: list[str] = []
        for _, is_table, block in blocks:
            if is_table:
                parts.extend(self._split_table(block))
            else:
                parts.extend(self._split_text(block))
        return parts

    def _doc_creator(self, content: str, title: str, source: str) -> list[Document]:
        section_context = f"Section: {title} \n\n {content}"
        if _word_count(section_context) <= _WHOLE_SECTION_WORD_COUNT:
            return [_document(section_context, title, source)]

        return [
            _document(_with_title(part, title), f"{title} (Part {index})", source)
            for index, part in enumerate(self._split(section_context), 1)
        ]

    @activity.defn
    async def chunk_sections(self, sections: list[PDFSection], source: str) -> list[Document]:
        chunks: list[Document] = []
        for section in sections:
            content = section.content.strip()
            if content:
                chunks.extend(self._doc_creator(content, section.title, source))
        return chunks


def _document(text: str, title: str, source: str) -> Document:
    return Document(
        page_content=text,
        metadata={
            "section_title": title,
            "source": source
        }
    )

def _collapse_padding(text: str) -> str:
    return "\n".join(" ".join(line.split()) for line in text.splitlines() if line.strip())

def _with_title(part: str, title: str) -> str:
    prefix = f"Section: {title}"
    if part.startswith(prefix):
        return part
    
    return f"{prefix}\n\n{part}"

def _word_count(text: str) -> int:
    return len(text.split())