"""Document Ingestion & Chunking module for Synthetic Dataset Generation.

Supports chunking text, Markdown files, and PDF documents into clean, manageable text chunks.
"""

from dataclasses import dataclass, field
import os
from typing import List, Optional


@dataclass
class DocumentChunk:
    """Dataclass representing a text chunk from a document."""

    id: str
    content: str
    source: Optional[str] = None
    metadata: dict = field(default_factory=dict)


def _pure_python_recursive_chunker(
    text: str, chunk_size: int = 1000, chunk_overlap: int = 200
) -> List[str]:
    """Pure Python fallback chunker if langchain-text-splitters is unavailable."""
    separators = ["\n\n", "\n", ". ", " ", ""]
    
    def split_text(sub_text: str, current_separators: List[str]) -> List[str]:
        if len(sub_text) <= chunk_size or not current_separators:
            return [sub_text.strip()] if sub_text.strip() else []
        
        sep = current_separators[0]
        splits = sub_text.split(sep)
        chunks = []
        current_chunk = ""
        
        for part in splits:
            part_str = part + sep if sep != "" else part
            if len(current_chunk) + len(part_str) <= chunk_size:
                current_chunk += part_str
            else:
                if current_chunk.strip():
                    chunks.append(current_chunk.strip())
                if len(part_str) > chunk_size and len(current_separators) > 1:
                    chunks.extend(split_text(part_str, current_separators[1:]))
                    current_chunk = ""
                else:
                    current_chunk = part_str
        
        if current_chunk.strip():
            chunks.append(current_chunk.strip())
        return chunks

    raw_chunks = split_text(text, separators)
    
    # Post-process overlap if needed
    if chunk_overlap <= 0 or len(raw_chunks) <= 1:
        return raw_chunks

    final_chunks = []
    for i, c in enumerate(raw_chunks):
        if i > 0 and len(final_chunks) > 0:
            prev_tail = final_chunks[-1][-chunk_overlap:]
            final_chunks.append(prev_tail + "\n" + c)
        else:
            final_chunks.append(c)
            
    return final_chunks


def chunk_text(
    text: str,
    source_name: str = "raw_text",
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
) -> List[DocumentChunk]:
    """Split raw text/markdown into structured document chunks.

    Args:
        text: The string content of the document.
        source_name: Optional label for the document source.
        chunk_size: Maximum characters per chunk.
        chunk_overlap: Overlapping character count between consecutive chunks.

    Returns:
        List[DocumentChunk]: List of extracted document chunks.
    """
    if not text.strip():
        return []

    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
        )
        string_chunks = splitter.split_text(text)
    except ImportError:
        string_chunks = _pure_python_recursive_chunker(
            text, chunk_size=chunk_size, chunk_overlap=chunk_overlap
        )

    document_chunks = []
    for idx, content in enumerate(string_chunks):
        document_chunks.append(
            DocumentChunk(
                id=f"{source_name}_chunk_{idx + 1}",
                content=content,
                source=source_name,
                metadata={"index": idx, "chunk_size": len(content)},
            )
        )

    return document_chunks


def load_pdf_file(filepath: str) -> str:
    """Extract plain text from a PDF file using pypdf."""
    try:
        import pypdf

        reader = pypdf.PdfReader(filepath)
        text_pages = []
        for page in reader.pages:
            extracted = page.extract_text()
            if extracted:
                text_pages.append(extracted)
        return "\n\n".join(text_pages)
    except ImportError:
        raise ImportError(
            "pypdf package is required to parse PDF files. Install it using 'pip install pypdf'."
        )


def chunk_file(
    filepath: str, chunk_size: int = 1000, chunk_overlap: int = 200
) -> List[DocumentChunk]:
    """Load a document file (Markdown, text, or PDF) and split it into chunks.

    Args:
        filepath: Path to the input document.
        chunk_size: Character size per chunk.
        chunk_overlap: Overlap between consecutive chunks.

    Returns:
        List[DocumentChunk]: List of document chunks.
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")

    ext = os.path.splitext(filepath)[1].lower()
    source_name = os.path.basename(filepath)

    if ext == ".pdf":
        text = load_pdf_file(filepath)
    else:
        with open(filepath, "r", encoding="utf-8") as f:
            text = f.read()

    return chunk_text(
        text=text,
        source_name=source_name,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
