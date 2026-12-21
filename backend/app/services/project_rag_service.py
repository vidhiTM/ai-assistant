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

from app.services.discussion_service import (
    build_discussion_context,
    get_project_meeting_notes
)

from app.services.question_service import (
    detect_question_intent,
    prepare_statistics_context,
    prepare_task_context,
    is_summary_analysis_question
)

from app.services.context_service import ContextLimitError

from app.services.question_service import generate_direct_answer

from app.services.intent_service import understand_question

from app.services.analytics_service import (
    generate_analytics_answer
)

rag_lock = RLock()

class LLMDisabledError(RuntimeError):
    pass


def build_hybrid_context(
    token,
    workspace_slug,
    project_id,
    question,
    existing_context=None
):

    if (
        detect_question_intent(question) == "hybrid"
        and os.getenv(
            "ENABLE_NAVIK_LLM",
            "false"
        ).lower() != "true"
    ):
        raise LLMDisabledError(
            "Navik AI data processing is disabled"
        )

    with rag_lock:

        access = validate_project_access(
            token,
            workspace_slug,
            project_id
        )

        workspace_id = access["workspace_id"]

        if existing_context is None:

            context = build_project_context(
                token,
                workspace_slug,
                project_id,
                issues_only=True
            )

        else:

            context = dict(existing_context)

            if any(
                str(issue.get("project_id")) != str(project_id)
                for issue in context["issues"]
            ):
                raise PermissionError("Issue project mismatch")
            

        intent = detect_question_intent(question)

        if intent == "statistics":

            return prepare_statistics_context(context)

        if intent == "tasks":

            return prepare_task_context(
                context,
                question
            )

        if is_summary_analysis_question(question):

            context["retrieval_mode"] = "analysis"
            context["relevant_documents"] = []

            return context

        documents = get_authorized_project_documents(
            token,
            workspace_slug,
            project_id
        )

        meetings = get_project_meeting_notes(
            token,
            workspace_slug,
            project_id
        )

        documents = list({
            str(document["id"]): document
            for document in documents + meetings
        }.values())

        context.update(
            build_discussion_context(
                token,
                workspace_slug,
                project_id,
                context["issues"],
                documents=documents,
                meetings=meetings
            )
        )

        prepared_documents = prepare_project_documents(
            documents,
            project_id
        )

        allowed_document_ids = []
        authorized_chunks = {}

        for document in prepared_documents:

            chunks = create_project_chunks(
                [document],
                workspace_id
            )

            for chunk in chunks:

                identity = (
                    str(chunk["document_id"]),
                    str(chunk["chunk_id"])
                )

                authorized_chunks[identity] = chunk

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

        for chunk in relevant_chunks:

            identity = (
                str(chunk["document_id"]),
                str(chunk["chunk_id"])
            )

            current_chunk = authorized_chunks.get(identity)

            if (
                current_chunk is None
                or str(chunk.get("workspace_id")) != str(workspace_id)
                or str(chunk.get("project_id")) != str(project_id)
                or chunk.get("text") != current_chunk.get("text")
                or chunk.get("title") != current_chunk.get("title")
            ):

                raise PermissionError(
                    "Retrieved document content mismatch"
                )

        context["relevant_documents"] = [
            {
                "document_id": chunk["document_id"],
                "title": chunk["title"],
                "text": chunk["text"],
                "chunk_id": chunk["chunk_id"],
                "distance": chunk["distance"]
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

    if (
        detect_question_intent(question) == "hybrid"
        and os.getenv(
            "ENABLE_NAVIK_LLM", "false"
        ).lower() == "true"
    ):

        validate_project_access(
            token,
            workspace_slug,
            project_id
        )

        intent = understand_question(question)

        if (
            intent.operation == "workload"
            or (
                intent.operation in ("count", "list")
                and intent.entity == "issues"
            )
        ):

            context = build_project_context(
                token,
                workspace_slug,
                project_id
            )

            answer = generate_analytics_answer(
                context,
                intent
            )

            if answer is not None:

                return {
                    "question": question,
                    "project_id": project_id,
                    "answer": answer,
                    "sources": []
                }

    context = build_hybrid_context(
        token,
        workspace_slug,
        project_id,
        question
    )

    direct_answer = generate_direct_answer(context, question)

    if direct_answer is not None:
        return {
            "question": question,
            "project_id": project_id,
            "answer": direct_answer,
            "sources": []
        }

    try:

        answer = generate_project_answer(
            question,
            context
        )

    except ContextLimitError as error:

        return {
            "question": question,
            "project_id": project_id,
            "answer": str(error),
            "sources": []
        }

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