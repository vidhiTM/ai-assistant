from datetime import date, datetime, timezone

from app.services.document_service import extract_document_text


def get_completion_status(issue):
    column = issue.get("board_column") or {}

    if column.get("is_done_column") is True:
        return "completed"

    if column.get("is_done_column") is False:
        return "incomplete"

    return "unknown"


def get_assignee_names(issue):
    assignees = issue.get("assignees") or []

    return [
        assignee["name"]
        for assignee in assignees
        if isinstance(assignee, dict)
        and assignee.get("name")
    ]


def get_overdue_status(issue, today):
    completion = get_completion_status(issue)
    due_date = issue.get("due_date")

    if completion == "completed":
        return False

    if completion == "unknown" or not due_date:
        return None

    try:
        deadline = date.fromisoformat(str(due_date)[:10])
        return deadline < today

    except (ValueError, TypeError):
        return None


def prepare_issue_details(issues, project_id):

    today = datetime.now(timezone.utc).date()
    prepared_issues = []

    for issue in issues:

        if str(issue.get("project_id")) != str(project_id):
            raise PermissionError("Issue project mismatch")

        column = issue.get("board_column") or {}
        sprint = issue.get("sprint") or {}
        epic = issue.get("epic") or {}

        prepared_issues.append({
            "issue_id": str(issue["id"]),
            "project_id": str(project_id),
            "key": issue.get("key"),
            "title": issue.get("title"),
            "description": extract_document_text(
                issue.get("description")
            ),
            "type": issue.get("type"),
            "priority": issue.get("priority"),
            "status": column.get("title") or "Unknown",
            "completion_status": get_completion_status(issue),
            "assignees": get_assignee_names(issue),
            "due_date": issue.get("due_date"),
            "follow_up_date": issue.get("follow_up_date"),
            "is_overdue": get_overdue_status(issue, today),
            "story_points": issue.get("story_points"),
            "estimated_hours": issue.get("estimated_hours"),
            "logged_hours": issue.get("logged_hours"),
            "sprint": sprint.get("name"),
            "epic": epic.get("title") or epic.get("name"),
            "comments_count": issue.get("comments_count"),
            "created_at": issue.get("created_at"),
            "updated_at": issue.get("updated_at")
        })

    return prepared_issues


def summarize_task_details(issues):

    return {
        "total_tasks": len(issues),

        "completed_tasks": sum(
            issue["completion_status"] == "completed"
            for issue in issues
        ),

        "pending_tasks": sum(
            issue["completion_status"] == "incomplete"
            for issue in issues
        ),

        "unknown_status_tasks": sum(
            issue["completion_status"] == "unknown"
            for issue in issues
        ),

        "overdue_tasks": sum(
            issue["is_overdue"] is True
            for issue in issues
        ),

        "critical_issues": sum(
            str(issue.get("priority")).lower() == "critical"
            for issue in issues
        ),

        "high_priority_issues": sum(
            str(issue.get("priority")).lower() == "high"
            for issue in issues
        )
    }