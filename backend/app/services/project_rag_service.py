import os

from threading import RLock

from app.services.navik_api_service import (
    validate_project_access,
    get_authorized_project_documents
)

from app.services.document_service import (
    prepare_project_documents
)

from app.services.chunk_service import (
    create_project_chunks
)

from app.services.project_vector_service import (
    sync_document_chunks,
    search_project_chunks
)

from app.services.project_ai_service import (
    build_project_context,
    generate_project_answer
)


rag_lock = RLock()


def build_hybrid_context(
    token,
    workspace_slug,
    project_id,
    question
):

    with rag_lock:

        access = validate_project_access(
            token,
            workspace_slug,
            project_id
        )

        workspace_id = access["workspace_id"]

        context = build_project_context(
            token,
            workspace_slug,
            project_id
        )

        documents = get_authorized_project_documents(
            token,
            workspace_slug,
            project_id
        )

        prepared_documents = prepare_project_documents(
            documents,
            project_id
        )

        allowed_document_ids = []

        for document in prepared_documents:

            chunks = create_project_chunks(
                [document],
                workspace_id
            )

            sync_document_chunks(
                workspace_id,
                project_id,
                document["document_id"],
                chunks
            )

            allowed_document_ids.append(
                document["document_id"]
            )

        relevant_chunks = search_project_chunks(
            question,
            workspace_id,
            project_id,
            allowed_document_ids,
            top_k=3
        )

        context["relevant_documents"] = [
            {
                "document_id": chunk["document_id"],
                "title": chunk["title"],
                "text": chunk["text"],
                "chunk_id": chunk["chunk_id"]
            }
            for chunk in relevant_chunks
        ]

        return context


def generate_hybrid_answer(
    token,
    workspace_slug,
    project_id,
    question
):

    if os.getenv(
        "ENABLE_NAVIK_LLM",
        "false"
    ).lower() != "true":

        raise RuntimeError(
            "Navik AI data processing is disabled"
        )

    context = build_hybrid_context(
        token,
        workspace_slug,
        project_id,
        question
    )

    answer = generate_project_answer(
        question,
        context
    )

    sources = [
        {
            "document_id": document["document_id"],
            "title": document["title"],
            "chunk_id": document["chunk_id"]
        }
        for document in context["relevant_documents"]
    ]

    return {
        "question": question,
        "project_id": project_id,
        "answer": answer,
        "sources": sources
    }