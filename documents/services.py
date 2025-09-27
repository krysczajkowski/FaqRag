from .models import Document, DocumentChunk
from .parsers import extract_and_chunk


def build_chunks_for_document(document: Document, chunk_size=800, overlap=10) -> int:
    # Delete old chunks 
    DocumentChunk.objects.filter(document=document).delete()

    # Extract and chunk
    chunks = extract_and_chunk(document.file.path, chunk_size=chunk_size, overlap_words=overlap)

    # Create document chunks in DB
    bulk = []
    for i, chunk in enumerate(chunks, start=1):
        bulk.append(DocumentChunk(
            document = document,
            index=i,
            page_from=chunk['page_from'],
            page_to=chunk['page_to'],
            text=chunk['text'],
        ))

    if bulk:
        DocumentChunk.objects.bulk_create(bulk)
    
    return len(bulk)