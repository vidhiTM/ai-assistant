
import chromadb

from pathlib import Path
from uuid import uuid4

from app.services.embedding_service import (
    generate_embeddings,
    generate_query_embedding
)


BASE_DIR = Path(__file__).resolve().parents[2]

DB_PATH = BASE_DIR / "chroma_db"


client = chromadb.PersistentClient(
    path=str(DB_PATH)
)


collection = client.get_or_create_collection(
    name="document_chunks",
    embedding_function=None,
    metadata={"hnsw:space": "cosine"}
)


def store_chunks(chunks):

    if not chunks:
        return 0

    texts = [chunk["text"] for chunk in chunks]

    embeddings = generate_embeddings(texts)

    ids = [
        str(uuid4())
        for chunk in chunks
    ]

    metadatas = [
        {
            "filename": chunk["filename"],
            "page_number": chunk["page_number"],
            "chunk_id": chunk["chunk_id"]
        }
        for chunk in chunks
    ]

    collection.add(
        ids=ids,
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas
    )

    return len(chunks)


def search_chunks(question, top_k=3):

    total_chunks = collection.count()

    if total_chunks == 0:
        return []

    query_embedding = generate_query_embedding(question)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, total_chunks),
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    retrieved_chunks = []

    for index, text in enumerate(results["documents"][0]):

        metadata = results["metadatas"][0][index]

        retrieved_chunks.append({
            "text": text,
            "filename": metadata["filename"],
            "page_number": metadata["page_number"],
            "chunk_id": metadata["chunk_id"],
            "distance": results["distances"][0][index]
        })

    return retrieved_chunks


def get_total_chunks():

    return collection.count()
