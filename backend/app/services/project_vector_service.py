import hashlib
import json

from app.services.vector_service import client

from app.services.embedding_service import (
    generate_embeddings,
    generate_query_embedding
)


project_collection = client.get_or_create_collection(
    name="navik_project_chunks",
    embedding_function=None,
    metadata={"hnsw:space": "cosine"}
)


def generate_chunk_id(chunk):

    identity = [
        chunk["workspace_id"],
        chunk["project_id"],
        chunk["document_id"],
        chunk["chunk_id"]
    ]

    return hashlib.sha256(
        json.dumps(identity).encode("utf-8")
    ).hexdigest()


def store_project_chunks(chunks):

    if not chunks:
        return 0

    texts = [chunk["text"] for chunk in chunks]

    embeddings = generate_embeddings(texts)

    ids = [
        generate_chunk_id(chunk)
        for chunk in chunks
    ]

    metadatas = [
        {
            "workspace_id": chunk["workspace_id"],
            "project_id": chunk["project_id"],
            "document_id": chunk["document_id"],
            "title": chunk["title"],
            "visibility": chunk["visibility"],
            "updated_at": chunk["updated_at"],
            "chunk_id": chunk["chunk_id"]
        }
        for chunk in chunks
    ]

    project_collection.upsert(
        ids=ids,
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas
    )

    return len(chunks)


def search_project_chunks(
    question,
    workspace_id,
    project_id,
    allowed_document_ids,
    top_k=3
):

    if not allowed_document_ids:
        return []

    filters = {
        "$and": [
            {
                "workspace_id": str(workspace_id)
            },
            {
                "project_id": str(project_id)
            },
            {
                "document_id": {
                    "$in": [
                        str(doc_id)
                        for doc_id in allowed_document_ids
                    ]
                }
            }
        ]
    }

    matching = project_collection.get(
        where=filters,
        include=[]
    )

    if not matching["ids"]:
        return []

    query_embedding = generate_query_embedding(
        question
    )

    results = project_collection.query(
        query_embeddings=[query_embedding],
        where=filters,
        n_results=min(
            top_k,
            len(matching["ids"])
        ),
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    retrieved_chunks = []

    for index, text in enumerate(
        results["documents"][0]
    ):

        metadata = results["metadatas"][0][index]

        retrieved_chunks.append({
            **metadata,
            "text": text,
            "distance": results["distances"][0][index]
        })

    return retrieved_chunks


def get_total_project_chunks():

    return project_collection.count()


def get_document_filter(
    workspace_id,
    project_id,
    document_id
):

    return {
        "$and": [
            {"workspace_id": str(workspace_id)},
            {"project_id": str(project_id)},
            {"document_id": str(document_id)}
        ]
    }


def get_document_chunks(
    workspace_id,
    project_id,
    document_id
):

    return project_collection.get(
        where=get_document_filter(
            workspace_id,
            project_id,
            document_id
        ),
        include=["documents", "metadatas"]
    )


def delete_project_document(
    workspace_id,
    project_id,
    document_id
):

    existing = get_document_chunks(
        workspace_id,
        project_id,
        document_id
    )

    ids = existing["ids"]

    if not ids:
        return 0

    project_collection.delete(ids=ids)

    return len(ids)


def sync_document_chunks(
    workspace_id,
    project_id,
    document_id,
    chunks
):

    for chunk in chunks:

        if (
            chunk["workspace_id"] != str(workspace_id)
            or chunk["project_id"] != str(project_id)
            or chunk["document_id"] != str(document_id)
        ):
            raise ValueError("Document scope mismatch")

    existing = get_document_chunks(
        workspace_id,
        project_id,
        document_id
    )

    existing_ids = set(existing["ids"])

    new_ids = {
        generate_chunk_id(chunk)
        for chunk in chunks
    }

    existing_data = {
        chunk_id: (text, metadata)
        for chunk_id, text, metadata in zip(
            existing["ids"],
            existing["documents"],
            existing["metadatas"]
        )
    }

    changed_chunks = []

    for chunk in chunks:

        chunk_id = generate_chunk_id(chunk)

        metadata = {
            key: value
            for key, value in chunk.items()
            if key != "text"
        }

        if existing_data.get(chunk_id) != (
            chunk["text"],
            metadata
        ):
            changed_chunks.append(chunk)

    stored = store_project_chunks(changed_chunks)

    obsolete_ids = existing_ids - new_ids

    if obsolete_ids:

        project_collection.delete(
            ids=list(obsolete_ids)
        )

    return {
        "stored_chunks": stored,
        "deleted_chunks": len(obsolete_ids),
        "unchanged_chunks": (
            len(chunks) - len(changed_chunks)
        )
    }