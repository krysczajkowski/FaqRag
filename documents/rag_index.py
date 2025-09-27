
from .models import Document, DocumentChunk
from .services import build_chunks_for_document
from langchain_core.documents import Document as LCDocument
from langchain_openai import OpenAIEmbeddings
from langchain_chroma import Chroma
import shutil
from django.conf import settings
from pathlib import Path

def _get_persist_path(document: Document) -> Path:
    """
    Return storage path of vector indexes for a document 
    """
    return Path(settings.BASE_DIR) / "indexes" / f"doc_{document.pk}"

def _get_embedding():
    return OpenAIEmbeddings(model="text-embedding-3-small")

def _get_vector_store(document: Document) -> Chroma:
    """
    Return vector store
    """
    persist = _get_persist_path(document)
    embedding = _get_embedding()

    return Chroma(
        collection_name = f"doc_{document.pk}",
        embedding_function = embedding,
        persist_directory=str(persist)
    )

def build_indexes_for_document(document: Document) -> int:
    """
    Build vectors for document's chunks
    """
    build_chunks_for_document(document)

    chunks = DocumentChunk.objects.filter(document=document).order_by("index")
    if not chunks.exists():
        return 0

    # Create langchain docs and ids
    langchain_docs = []
    langchain_ids = []
    for chunk in chunks:
        metadata = {
            "document_id": document.pk,
            "chunk_index": chunk.index,
            "page_from": chunk.page_from,
            "page_to": chunk.page_to
        }
        langchain_docs.append(LCDocument(page_content=chunk.text, metadata=metadata))
        langchain_ids.append(f"{document.pk}-{chunk.index}")

    # Delete previous indexes if exist
    persist = _get_persist_path(document)
    if persist.exists():
        shutil.rmtree(persist)

    # Create vector store and add elements
    vector_store = _get_vector_store(document)
    vector_store.add_documents(documents=langchain_docs, ids=langchain_ids)

    # Return number of langchain docs (and indexes) created
    return len(langchain_docs)

def query_vector_db(document: Document, query: str, k:int = 2):
    """
    Search vector database providing a doc, query
    """
    vector_store = _get_vector_store(document)

    return vector_store.similarity_search(query, k=k)

def get_retriever(document: Document, k: int = 4):
    return _get_vector_store(document).as_retriever(search_kwargs={"k": k})
