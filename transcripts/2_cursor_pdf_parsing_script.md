# PDF parsing script
_Exported on 25/12/2026 at 14:25:39 GMT from Cursor (3.30.14)_

---

**User**

can u retrigger parsing of  @sample_pdfs/pdf1.pdf @app/parsing/pdf_parser.py:14 using PDFParser, write a small python script to trigger this parsing and share me the path tot he markdown that will be generated. 

---

**Cursor**

I'll inspect the PDF parser, the sample PDF, and how markdown output is written so we can trigger a parse and report the generated path.

The parser already has cell matching on. I’ll add a small script, parse `sample_pdfs/pdf1.pdf` with `PdfParser`, and write the markdown to a temp file.

Parsing finished. `sample_pdfs/pdf1.pdf` was run through `PdfParser` and produced 728 sections and 815,186 characters of markdown.

You can read the extracted markdown here:

`/var/folders/h9/zp4_pjdd1bj_zsd205nb2tzw0000gn/T/csrag-pdf-parse/pdf1.md`

The trigger script is `scripts/parse_pdf.py`. Re-run it with:

```bash
uv run python scripts/parse_pdf.py
```

---

**User**

Please a from_settings method to @app/parsing/pdf_parser.py similar to @app/parsing/section_chunker.py 

---

**Cursor**

`SectionChunker.from_settings` maps config fields into the constructor. I’ll add the same pattern on `PdfParser`, using the PDF settings and a lazy Docling converter.

`PdfParser.from_settings` is now on `PdfParser`, matching the `SectionChunker` pattern.

```31:39:app/parsing/pdf_parser.py
    @classmethod
    def from_settings(cls, settings: Settings) -> "PdfParser":
        return cls(
            max_pages=settings.pdf_max_pages,
            max_file_size_mb=settings.pdf_max_file_size_mb,
            do_ocr=settings.pdf_do_ocr,
            converter=None,
        )
```

Call it as `PdfParser.from_settings(settings)`. It reads `pdf_max_pages`, `pdf_max_file_size_mb`, and `pdf_do_ocr`, and leaves `converter` as `None` so Docling is built on first parse. A check with default settings produced `max_pages=500`, `max_bytes=52428800`, `do_ocr=False`, and `converter=None`.

---

**User**

inside @app/parsing/section_chunker.py:8 add a simple method _split_table which will take table as a string and should return a list of str. 

this function should first collapse any unnecessary passings using the @app/parsing/section_chunker.py:57 

then take the collapsed text and do chunking using the @app/parsing/section_chunker.py:27 in this one we should return all the parts fetched after chunking in a list and then return that list



---

**Cursor**

I’ll add `_split_table` on `SectionChunker`: collapse table padding first, then return the text from each `TableChunker` chunk.

`_split_table` is now a method on `SectionChunker`. It collapses table padding, chunks the result with `self.table`, and returns the chunk texts as a list of strings.

```48:50:app/parsing/section_chunker.py
    def _split_table(self, table: str) -> list[str]:
        collapsed = _collapse_padding(table)
        return [chunk.text for chunk in self.table.chunk(collapsed)]
```

A padded markdown table collapsed to single-spaced rows, then split into 3 string parts, each keeping the header and separator.

---

**User**

lets add a new function _split_text which will take a text as a str and return a list of str

1. we should collapse any padding on the text

2. if there is no valid collapsed text we should return an empty list

3. on the collapsed text we will do a word count using @app/parsing/section_chunker.py:71  and check if it is in the limit of @app/parsing/section_chunker.py:19 if it is then return the collapsed text as is in a new list

4. if not then do the chunking of collapsed text using @app/parsing/section_chunker.py:22 and also apply @app/parsing/section_chunker.py:31 , now with all of the chunks retrieved we can go one by one on all of these, and prepend the overlap (prefix) from chunk.context if context is available (we can check the "context" property) and then strip the chunk from any spaces and retrun all these modified chunks in a list

---

**Cursor**

`_split_text` needs the chunker size, recursive chunker, and overlap refinery, so I’ll add it as a method next to `_split_table` and follow the collapse, limit, then overlap steps.

`_split_text` is now on `SectionChunker`. It collapses padding, returns early for empty or short text, and otherwise chunks with overlap.

```52:69:app/parsing/section_chunker.py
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
```

Whitespace-only input returns `[]`. Text within `chunk_size` words is returned as one collapsed string. Longer text is split with `RecursiveChunker`, refined with prefix overlap, and each later chunk is prefixed with `chunk.context` when that value is present. A 49-word sample with `chunk_size=20` and overlap 5 produced 3 stripped parts, with later parts starting on `word16` and `word36`.

---

**User**

now lets write a _split method in the SectionChunker class, it will take context as a str and return a list of str

1. we will parse the content using @app/parsing/section_chunker.py:21 

2. we need to then allocate the tables to _split_tables and text to _split text but first
we need to ensure that we dont loose the ordering, for that we can prepare the chunks alongside their start_index i.e. we can have array with first all the text chunks and start_index, and then extend it to include tables with start_index and then sort them based on start_index 

3. once the sorted list is ready we can iterate on all the blocks of the list and if it is a table, allocate it to _split_Table otherwise allocate to _split_text

---

**Cursor**

I’ll add `_split` so MarkdownChef separates text and tables, then restore document order with `start_index` before sending each block to `_split_text` or `_split_table`.

`_split` is now on `SectionChunker`. It parses markdown with `MarkdownChef`, keeps text and tables in document order, then sends each block to the matching splitter.

```71:86:app/parsing/section_chunker.py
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
```

Text chunks are collected first, tables are appended, and the combined list is sorted by `start_index`. Tables go to `_split_table`; everything else goes to `_split_text`. A sample with intro text, two tables, and closing text came back in that same order.

---

**User**

lets write once more function _doc_creator which will take context of a section, title of a section and the source doc, and returns a list of Langchain Document:


1. we will prepare the section context by creating a string - "Section: {title} \n\n {content} 

2. then we will check the word count with _WHOLE_SECTION_WORD_COUNT and if it is under the limit, we will create document right away otherwise:

3. we will split the context using _split and then create the document using the split making sure that the page context of the document is in the form of "Section: {title} \n\n {content} 

---

**Cursor**

I’ll add `_doc_creator` so a short section becomes one titled LangChain document, and a long section is split first, with every document keeping the `Section: {title}` page content.

`_doc_creator` is now on `SectionChunker`. It builds titled section text, keeps short sections as one LangChain document, and splits longer sections while keeping the same title prefix on every document.

```88:98:app/parsing/section_chunker.py
    def _doc_creator(self, content: str, title: str, source: str) -> list[Document]:
        section_context = f"Section: {title} \n\n {content}"
        if _word_count(section_context) <= _WHOLE_SECTION_WORD_COUNT:
            return [_document(section_context, title, source)]

        return [
            _document(_with_title(part, title), title, source)
            for part in self._split(section_context)
        ]
```

The word count uses the prepared `Section: {title}` string against `_WHOLE_SECTION_WORD_COUNT`. Sections at or under 800 words become one document. Longer sections go through `_split`, and each part is stored with `Section: {title}` plus `section_title` and `source` metadata. A short sample produced 1 document; an 821-word sample produced 41 titled documents.

---

**User**

can u quicly test @app/parsing/section_chunker.py using the markdown created in the above disacussion which is present here and show me the output of the langchain documents created: /var/folders/h9/zp4_pjdd1bj_zsd205nb2tzw0000gn/T/csrag-pdf-parse/pdf1.md

---

**Cursor**

I’ll run the chunker against the saved `pdf1.md` markdown and print the LangChain documents it produces. First I’m checking how that file is structured and whether the current chunker entry points run cleanly.

The chunker failed on `_split(section_context, 1)`: `_split` only accepts the markdown string. I’ll move the `1` onto `enumerate` so part numbers start at 1, then rerun against `pdf1.md`.

The chunker ran on `/var/folders/h9/zp4_pjdd1bj_zsd205nb2tzw0000gn/T/csrag-pdf-parse/pdf1.md` and produced **679 LangChain documents**.

The first run failed because `_doc_creator` called `_split(section_context, 1)`. I changed that to `enumerate(self._split(section_context), 1)` so long sections can split and part numbers start at 1.

Markdown headings were turned into 733 sections, 656 of them with content. Chunking used `chunk_size=600` and `overlap=100`.

| Result | Count |
|---|---|
| Documents | 679 |
| Split documents | 29 |
| Average size | 1,156 characters |
| Smallest / largest | 29 / 13,818 characters |

Sample documents:

**Document 1**
```text
metadata: {'section_title': 'GROWTH IN EVERY DIRECTION', 'source': '.../pdf1.md'}

Section: GROWTH IN EVERY DIRECTION

<!-- image -->
...
ANNUAL REPORT 2025-26
```

**Document 2**
```text
metadata: {'section_title': 'Secretarial Auditors', 'source': '.../pdf1.md'}

Section: Secretarial Auditors

CIN: U15200TZ2014PLC020554
```

**Split document, Part 1**
```text
metadata: {'section_title': 'Date: May 28, 2026 Registered office: (Part 1)', 'source': '.../pdf1.md'}

Section: Date: May 28, 2026 Registered office:
SF. No. 43/1-4, Pattakaranpalayam, Perundurai, Erode, Tamilnadu, India - 638057
...
```

**Split document, Part 2**
```text
metadata: {'section_title': 'Date: May 28, 2026 Registered office: (Part 2)', 'source': '.../pdf1.md'}

Section: Date: May 28, 2026 Registered office:

| Name of the Director | Ms. Anitha S |
| Age | 48 Years |
| DIN | 02926355 |
...
```

**Last document**
```text
metadata: {'section_title': 'MILKY MIST DAIRY FOOD LIMITED', 'source': '.../pdf1.md'}

Section: MILKY MIST DAIRY FOOD LIMITED

CIN : U15200TZ2014PLC020554
Registered Office: SF. No. 43/1-4, Pattakkaranpalayam, Perundurai - 638 057, Erode District, Tamil Nadu, India
```

---

**User**

in the @app/repositories/vector_repository.py add a simple _ensure_collection method, which uses the client to check if collection exist and if not then create_collection is called

---

**Cursor**

`QdrantVectorStore` fails if the collection is missing, so I’ll add `_ensure_collection` and call it before the store is created.

`_ensure_collection` is now on `VectorRepository`. It checks whether the Qdrant collection exists and creates it only when it is missing.

```35:45:app/repositories/vector_repository.py
    def _ensure_collection(self) -> None:
        if self.client.collection_exists(self.collection_name):
            return

        vector_size = len(self.embedding.embed_documents(["dummy_text"])[0])
        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
        )
```

`__init__` calls this before creating `QdrantVectorStore`, because the store raises if the collection is not already there. Collection size comes from the embedding model, and distance is cosine. An in-memory check created `documents` on first init and left it unchanged on the second.

---

**User**

add a simple upsert method as well, we will get a document_id as UUId and a list of langchain document, which we will add to the vector store, 

---

**Cursor**

`upsert` is now on `VectorRepository`. It takes a document UUID and a list of LangChain documents, stamps `document_id` onto each chunk’s metadata, and adds them to the Qdrant store.

```47:57:app/repositories/vector_repository.py
    def upsert(self, document_id: UUID, documents: list[Document]) -> None:
        payload = []
        for document in documents:
            metadata = dict(document.metadata)
            metadata["document_id"] = str(document_id)
            payload.append(
                Document(page_content=document.page_content, metadata=metadata)
            )
        if payload:
            self.store.add_documents(payload)
```

An in-memory check stored 2 chunks, and both payloads included the same `document_id` along with the original `section_title` and `source` metadata.

---

**User**

lets also add a search method to call similarity search on the store

---

**Cursor**

`search` is now on `VectorRepository`. It runs similarity search on the Qdrant store and returns up to `search_k` LangChain documents.

```60:61:app/repositories/vector_repository.py
    def search(self, query: str) -> list[Document]:
        return self.store.similarity_search(query, k=self.search_k)
```

An in-memory check with `search_k=2` returned 2 stored chunks for the query.

