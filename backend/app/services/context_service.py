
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


def prepare_project_comparison_context(context):

    project_summaries = []

    for project in context.get("projects", []):

        issues = project.get("issues", [])
        summary = project.get("issue_summary", {})

        overdue = [
            issue for issue in issues
            if issue.get("is_overdue") is True
        ]

        critical_pending = [
            issue for issue in issues
            if str(issue.get("priority")).lower() == "critical"
            and issue.get("completion_status") == "incomplete"
        ]

        high_pending = [
            issue for issue in issues
            if str(issue.get("priority")).lower() == "high"
            and issue.get("completion_status") == "incomplete"
        ]

        total = summary.get("total_issues")
        completed = summary.get("completed_issues")

        completion_rate = (
            round(completed / total * 100, 2)
            if isinstance(total, int)
            and total > 0
            and isinstance(completed, int)
            else None
        )

        def issue_example(issue):
            return {
                "key": issue.get("key"),
                "title": issue.get("title"),
                "status": issue.get("status"),
                "priority": issue.get("priority"),
                "completion_status": issue.get("completion_status"),
                "due_date": issue.get("due_date"),
                "is_overdue": issue.get("is_overdue")
            }

        project_summaries.append({
            "project_id": project["project_id"],
            "project": project.get("project", {}),
            "issue_summary": summary,
            "task_summary": project.get("task_summary", {}),
            "completion_rate_percent": completion_rate,
            "total_members": project.get("total_members"),
            "total_sprints": project.get("total_sprints"),
            "overdue_count": len(overdue),
            "critical_pending_count": len(critical_pending),
            "high_priority_pending_count": len(high_pending),
            "overdue_examples": [
                issue_example(issue)
                for issue in overdue[:5]
            ],
            "critical_pending_examples": [
                issue_example(issue)
                for issue in critical_pending[:5]
            ],
            "high_priority_pending_examples": [
                issue_example(issue)
                for issue in high_pending[:5]
            ]
        })

    return {
        "workspace": context["workspace"],
        "total_accessible_projects": context.get(
            "total_accessible_projects"
        ),
        "project_status_breakdown": context.get(
            "project_status_breakdown", {}
        ),
        "issue_summary": context.get("issue_summary", {}),
        "retrieval_mode": "project_comparison",
        "projects": project_summaries,
        "relevant_documents": [],
        "data_limitations": [
            "Issue examples are limited to five per category.",
            "Unknown completion status is not confirmed incomplete.",
            "Priority and overdue categories may overlap.",
            "Completion percentage is a current snapshot, not progress speed.",
            "Documents, comments and meeting notes were not retrieved."
        ]
    }