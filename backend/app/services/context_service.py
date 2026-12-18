
import json
import os


MAX_CONTEXT_CHARS = int(
    os.getenv("NAVIK_MAX_CONTEXT_CHARS", "150000")
)


class ContextLimitError(Exception):
    pass


def compact_data(value):

    if isinstance(value, dict):

        return {
            key: compact_data(item)
            for key, item in value.items()
            if item is not None
        }

    if isinstance(value, list):

        return [
            compact_data(item)
            for item in value
        ]

    return value


def rank_documents(documents, top_k=8):

    unique_documents = {}

    for document in documents:

        identity = (
            document.get("project_id"),
            document.get("document_id"),
            document.get("chunk_id")
        )

        existing = unique_documents.get(identity)

        if (
            existing is None
            or document.get("distance", float("inf"))
            < existing.get("distance", float("inf"))
        ):
            unique_documents[identity] = document

    ranked = sorted(
        unique_documents.values(),
        key=lambda document: document.get(
            "distance",
            float("inf")
        )
    )

    return ranked[:top_k]


def prepare_project_prompt_context(context):

    prepared = compact_data(context)

    prepared["relevant_documents"] = rank_documents(
        prepared.get("relevant_documents", []),
        top_k=3
    )

    return prepared


def prepare_workspace_prompt_context(context):

    prepared = compact_data(context)

    prepared["relevant_documents"] = rank_documents(
        prepared.get("relevant_documents", []),
        top_k=8
    )

    # Documents already exist in the global context.
    # Avoid sending the same chunks twice.
    for project in prepared.get("projects", []):

        project.pop("relevant_documents", None)

    return prepared


def serialize_context(context):

    serialized = json.dumps(
        context,
        ensure_ascii=False,
        separators=(",", ":")
    )

    if len(serialized) > MAX_CONTEXT_CHARS:

        raise ContextLimitError(
            "The available context is too large. "
            "Please narrow your question to a specific "
            "project, task, document or topic."
        )

    return serialized


def serialize_prompt_context(context):

    prepared = compact_data(context)

    try:

        return serialize_context(prepared)

    except ContextLimitError:

        pass

    # Remove retrieval metadata that is not needed
    # for generating the answer.
    def remove_retrieval_metadata(value):

        if isinstance(value, dict):

            return {
                key: remove_retrieval_metadata(item)
                for key, item in value.items()
                if key != "distance"
            }

        if isinstance(value, list):

            return [
                remove_retrieval_metadata(item)
                for item in value
            ]

        return value

    reduced = remove_retrieval_metadata(prepared)

    # Never silently remove issue records,
    # comments or document content.
    return serialize_context(reduced)
