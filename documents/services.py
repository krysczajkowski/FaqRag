from .models import Document, DocumentChunk
from .parsers import extract_and_chunk

def build_chunks_for_document(document: Document, chunk_size=800, overlap=10) -> int:
    # Delete old chunks 
    DocumentChunk.objects.filter(document=document).delete()

    # Extract and chunk
    items = extract_and_chunk(document.file.path, chunk_size=chunk_size, overlap_words=overlap)

    bulk = []
    for i, it in enumerate(items, start=1):
        bulk.append(DocumentChunk(
            document = document,
            index=i,
            page_from=it['page_from'],
            page_to=it['page_to'],
            text=it['text'],
        ))
    if bulk:
        DocumentChunk.objects.bulk_create(bulk)
    
    return len(bulk)