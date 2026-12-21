
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from app.services.navik_api_service import (
    get_workspace_details,
    get_all_paginated_data
)

from app.services.project_ai_service import (
    build_project_context
)


def build_workspace_context(token, workspace_slug, issues_only=False):

    workspace = get_workspace_details(
        token,
        workspace_slug
    )

    workspace_id = str(workspace["id"])

    projects = get_all_paginated_data(
        token,
        workspace_slug,
        "projects"
    )

    accessible_projects = {
        str(project["id"]): project
        for project in projects
        if str(project.get("workspace_id")) == workspace_id
    }

    project_contexts = []
    status_counts = Counter()

    total_issues = 0
    completed_issues = 0
    incomplete_issues = 0
    unknown_issues = 0

    # Fetch individual project context
    def fetch_project_context(project_id):

        context = build_project_context(
            token,
            workspace_slug,
            project_id,
            issues_only=issues_only
        )

        return project_id, context

    # Retrieve project data concurrently
    with ThreadPoolExecutor(max_workers=4) as executor:

        results = list(
            executor.map(
                fetch_project_context,
                accessible_projects
            )
        )

    # Aggregate project statistics
    for project_id, context in results:

        summary = context["issue_summary"]

        total_issues += summary["total_issues"]
        completed_issues += summary["completed_issues"]
        incomplete_issues += summary["incomplete_issues"]
        unknown_issues += summary["unknown_completion_status"]

        status = context["project"].get("status") or "Unknown"

        status_counts[status] += 1

        project_contexts.append({
            "project_id": project_id,
            **context
        })

    return {
        "workspace": {
            "id": workspace_id,
            "name": workspace.get("name"),
            "slug": workspace.get("slug")
        },
        "total_accessible_projects": len(accessible_projects),
        "project_status_breakdown": dict(status_counts),
        "issue_summary": {
            "total_issues": total_issues,
            "completed_issues": completed_issues,
            "incomplete_issues": incomplete_issues,
            "unknown_completion_status": unknown_issues
        },
        "projects": project_contexts
    }
