import os

from app.services.navik_api_service import (
    get_all_paginated_data,
    get_authorized_project_documents,
    validate_project_access
)

from app.services.document_service import (
    extract_document_text
)


def prepare_comment(comment, parent_field, parent_id):

    if (
        comment.get(parent_field) is not None
        and str(comment[parent_field]) != str(parent_id)
    ):
        raise PermissionError("Comment scope mismatch")

    user = comment.get("user") or {}

    return {
        "comment_id": str(comment["id"]),
        "author": user.get("name"),
        "body": extract_document_text(
            comment.get("body")
        ),
        "quoted_text": extract_document_text(
            comment.get("quoted_text")
        ),
        "resolved": comment.get("resolved"),
        "created_at": comment.get("created_at"),
        "updated_at": comment.get("updated_at"),
        "replies": [
            prepare_comment(reply, parent_field, parent_id)
            for reply in (comment.get("replies") or [])
        ]
    }


def get_issue_discussions(
    token,
    workspace_slug,
    project_id,
    issues
):

    discussions = []

    for issue in issues:

        if str(issue.get("project_id")) != str(project_id):
            raise PermissionError("Issue project mismatch")

        if issue.get("comments_count") == 0:
            continue

        issue_id = issue["issue_id"]

        comments = get_all_paginated_data(
            token,
            workspace_slug,
            f"issues/{issue_id}/comments"
        )

        discussions.append({
            "issue_id": issue_id,
            "issue_key": issue.get("key"),
            "issue_title": issue.get("title"),
            "comments": [
                prepare_comment(
                    comment,
                    "issue_id",
                    issue_id
                )
                for comment in comments
            ]
        })

    return discussions


def get_document_discussions(
    token,
    workspace_slug,
    documents
):

    discussions = []

    for document in documents:

        document_id = str(document["id"])

        if document.get("comments_count") == 0:
            continue

        comments = get_all_paginated_data(
            token,
            workspace_slug,
            f"documents/{document_id}/comments"
        )

        discussions.append({
            "document_id": document_id,
            "document_title": document.get("title"),
            "comments": [
                prepare_comment(
                    comment,
                    "document_id",
                    document_id
                )
                for comment in comments
            ]
        })

    return discussions


def get_project_meeting_notes(
    token,
    workspace_slug,
    project_id
):

    documents = get_all_paginated_data(
        token,
        workspace_slug,
        f"projects/{project_id}/mom"
    )

    meetings = []

    for document in documents:

        if str(document.get("project_id")) != str(project_id):
            raise PermissionError("MOM project mismatch")

        if document.get("category") != "mom":
            raise PermissionError("Unexpected document category")

        if document.get("type") == "document":
            meetings.append(document)

    return meetings


def build_discussion_context(
    token,
    workspace_slug,
    project_id,
    issues,
    documents=None,
    meetings=None
):

    validate_project_access(
        token,
        workspace_slug,
        project_id
    )

    comments_enabled = os.getenv(
        "ENABLE_NAVIK_COMMENTS",
        "false"
    ).lower() == "true"

    if documents is None:

        documents = get_authorized_project_documents(
            token,
            workspace_slug,
            project_id
        )

    if meetings is None:

        meetings = get_project_meeting_notes(
            token,
            workspace_slug,
            project_id
        )

    all_documents = {
        str(document["id"]): document
        for document in documents + meetings
    }

    issue_discussions = []
    document_discussions = []

    if comments_enabled:

        authorized_issues = get_all_paginated_data(
            token,
            workspace_slug,
            f"projects/{project_id}/issues"
        )

        allowed_issue_ids = {
            str(issue["id"])
            for issue in authorized_issues
            if str(issue.get("project_id")) == str(project_id)
        }

        if any(
            str(issue["issue_id"]) not in allowed_issue_ids
            for issue in issues
        ):
            raise PermissionError("Issue access denied")

        issue_discussions = get_issue_discussions(
            token,
            workspace_slug,
            project_id,
            issues
        )

        document_discussions = get_document_discussions(
            token,
            workspace_slug,
            list(all_documents.values())
        )

    return {
        "comments_enabled": comments_enabled,

        "issue_discussions": issue_discussions,

        "document_discussions": document_discussions,

        "meeting_notes": [
            {
                "document_id": str(meeting["id"]),
                "title": meeting.get("title"),
                "content": extract_document_text(
                    meeting.get("content")
                ),
                "created_at": meeting.get("created_at"),
                "updated_at": meeting.get("updated_at")
            }
            for meeting in meetings
        ],

        "total_meeting_notes": len(meetings)
    }