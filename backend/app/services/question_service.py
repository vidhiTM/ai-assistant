
import re


SUMMARY_PATTERNS = (
    r"how many (?:active )?projects(?: are active| are there)?",
    r"how many (?:completed |pending |overdue |critical |high priority )?(?:tasks|issues)(?: are there)?",
    r"how many (?:tasks|issues) are (?:completed|pending|overdue|critical|high priority)",
    r"how many (?:members|sprints)(?: are there)?",
    r"what is the total number of (?:projects|tasks|issues)",
)


TASK_PATTERNS = (
    (
        r"(?:which|list|show me) (?:tasks|issues) (?:are )?overdue",
        "overdue"
    ),
    (
        r"(?:which|list|show me) (?:tasks|issues) (?:are )?pending",
        "pending"
    ),
    (
        r"(?:which|list|show me) (?:tasks|issues) (?:are )?completed",
        "completed"
    ),
    (
        r"(?:which|list|show me) (?:tasks|issues) (?:have )?(?:critical priority|are critical)",
        "critical"
    ),
    (
        r"(?:which|list|show me) (?:tasks|issues) (?:have )?(?:high priority|are high priority)",
        "high"
    ),
)


def normalize_question(question):

    return " ".join(question.lower().split()).rstrip("?.!")


def get_task_filter(question):

    text = normalize_question(question)

    for pattern, filter_type in TASK_PATTERNS:

        if re.fullmatch(pattern, text):

            return {
                "type": filter_type
            }

    match = re.fullmatch(
        r"(?:who is assigned to|what is the status of|what is the description of|show details of) ([a-z][a-z0-9_-]*-\d+)",
        text
    )

    if match:

        return {
            "type": "issue_key",
            "value": match.group(1)
        }

    match = re.fullmatch(
        r"(?:what|which) (?:tasks|issues) are assigned to ([\w .'-]+)",
        text
    )

    if match:

        name = match.group(1).strip()

        if not re.search(
            r"\b(and|or|why|with|from|in|that|which|who|whose|during|before|after)\b",
            name
        ):

            return {
                "type": "assignee",
                "value": name
            }

    return None


def detect_question_intent(question):

    text = normalize_question(question)

    if any(
        re.fullmatch(pattern, text)
        for pattern in SUMMARY_PATTERNS
    ):
        return "statistics"

    if get_task_filter(question) is not None:

        return "tasks"

    return "hybrid"


def prepare_statistics_context(context):

    prepared = dict(context)

    prepared.pop("issues", None)
    prepared.pop("issue_discussions", None)
    prepared.pop("document_discussions", None)
    prepared.pop("meeting_notes", None)

    prepared["relevant_documents"] = []

    if "projects" in prepared:

        prepared["projects"] = [
            prepare_statistics_context(project)
            for project in prepared["projects"]
        ]

    prepared["retrieval_mode"] = "statistics"

    return prepared


def issue_matches_filter(issue, task_filter):

    filter_type = task_filter["type"]

    if filter_type == "overdue":
        return issue.get("is_overdue") is True

    if filter_type == "pending":
        return issue.get("completion_status") == "incomplete"

    if filter_type == "completed":
        return issue.get("completion_status") == "completed"

    if filter_type in ("critical", "high"):
        return str(issue.get("priority")).lower() == filter_type

    if filter_type == "issue_key":

        return (
            str(issue.get("key") or "").lower()
            == task_filter["value"].lower()
        )

    if filter_type == "assignee":

        name = task_filter["value"].casefold()

        return any(
            name == str(assignee).casefold()
            or name in str(assignee).casefold().split()
            for assignee in (issue.get("assignees") or [])
        )

    raise ValueError("Unsupported task filter")


def prepare_task_context(context, question):

    task_filter = get_task_filter(question)

    if task_filter is None:

        raise ValueError("No supported task filter")

    prepared = prepare_statistics_context(context)

    prepared["retrieval_mode"] = "tasks"
    prepared["task_filter"] = task_filter

    if "projects" in context:

        prepared["projects"] = [
            prepare_task_context(project, question)
            for project in context["projects"]
        ]

        prepared["matched_issue_count"] = sum(
            project["matched_issue_count"]
            for project in prepared["projects"]
        )

    else:

        matched_issues = [
            dict(issue)
            for issue in context["issues"]
            if issue_matches_filter(issue, task_filter)
        ]

        # Listing questions do not need long descriptions.
        # Keep descriptions for specific issue queries.
        if task_filter["type"] != "issue_key":

            for issue in matched_issues:

                issue.pop("description", None)

        prepared["issues"] = matched_issues

        prepared["matched_issue_count"] = len(
            matched_issues
        )

    return prepared


def generate_statistics_answer(context, question):

    text = normalize_question(question)

    projects = context.get("projects", [context])
    summary = context.get("issue_summary", {})

    if "projects" in text:

        if "active" in text:
            count = context.get(
                "project_status_breakdown", {}
            ).get("active")

            label = "active projects"

        else:
            count = context.get("total_accessible_projects")
            label = "accessible projects"

    elif "members" in text:

        if "projects" in context:
            return (
                "A unique workspace member count is not "
                "available from project membership totals."
            )

        count = context.get("total_members")
        label = "project members"

    elif "sprints" in text:

        values = [
            project.get("total_sprints")
            for project in projects
        ]

        count = (
            sum(values)
            if all(isinstance(v, int) for v in values)
            else None
        )

        label = "sprints"

    elif "overdue" in text:

        values = [
            project.get("task_summary", {}).get("overdue_tasks")
            for project in projects
        ]

        count = (
            sum(values)
            if all(isinstance(v, int) for v in values)
            else None
        )

        label = "overdue issues"

    elif "critical" in text or "high priority" in text:

        key = (
            "critical_issues"
            if "critical" in text
            else "high_priority_issues"
        )

        values = [
            project.get("task_summary", {}).get(key)
            for project in projects
        ]

        count = (
            sum(values)
            if all(isinstance(v, int) for v in values)
            else None
        )

        label = (
            "critical issues"
            if "critical" in text
            else "high-priority issues"
        )

    elif "completed" in text:

        count = summary.get("completed_issues")
        label = "completed issues"

    elif "pending" in text:

        count = summary.get("incomplete_issues")
        label = "pending issues"

    else:

        count = summary.get("total_issues")
        label = "issues"

    if count is None:
        return "The requested count is not available."

    answer = f"There are **{count} {label}** in the accessible scope."

    if "pending" in text or "completed" in text:

        unknown = summary.get("unknown_completion_status")

        if unknown:
            answer += (
                f"\n\nNote: {unknown} issues have an unknown "
                "completion status and are excluded from this count."
            )

    return answer


def generate_task_answer(context, question):

    text = normalize_question(question)

    task_filter = context.get("task_filter", {})

    projects = context.get("projects", [context])

    matched = []

    for project in projects:

        project_name = (
            project.get("project", {}).get("name")
            or "Project"
        )

        for issue in project.get("issues", []):

            matched.append((project_name, issue))

    if not matched:
        return "No matching issues were found in the accessible scope."

    lines = [
        f"Found **{len(matched)} matching issues**.",
        ""
    ]

    for index, (project_name, issue) in enumerate(matched, start=1):

        key = issue.get("key") or "Unknown key"
        title = issue.get("title") or "Untitled"
        status = issue.get("status") or "Unknown"
        priority = issue.get("priority") or "Unknown"

        assignees = ", ".join(
            issue.get("assignees") or []
        ) or "Unassigned"

        if task_filter.get("type") == "issue_key":

            if text.startswith("who is assigned to"):

                lines.append(
                    f"- **{key} ({project_name}):** {assignees}"
                )

            elif text.startswith("what is the status of"):

                lines.append(
                    f"- **{key} ({project_name}):** {status}"
                )

            elif text.startswith("what is the description of"):

                description = (
                    issue.get("description")
                    or "Description unavailable."
                )

                lines.append(
                    f"**{key} ({project_name})**\n\n{description}"
                )

            else:

                lines.extend([
                    f"### {key} — {title}",
                    f"- Project: {project_name}",
                    f"- Status: {status}",
                    f"- Priority: {priority}",
                    f"- Assignees: {assignees}",
                    f"- Due date: {issue.get('due_date') or 'Unavailable'}",
                    f"- Description: {issue.get('description') or 'Unavailable'}",
                    ""
                ])

        else:

            lines.append(
                f"{index}. **{key} — {title}**"
                f" | Project: {project_name}"
                f" | Status: {status}"
                f" | Priority: {priority}"
                f" | Assignees: {assignees}"
            )

    return "\n".join(lines)


def generate_direct_answer(context, question):

    mode = context.get("retrieval_mode")

    if mode == "statistics":
        return generate_statistics_answer(context, question)

    if mode == "tasks":
        return generate_task_answer(context, question)

    return None


def is_summary_analysis_question(question):

    text = normalize_question(question)

    detailed_content_keywords = (
        "document", "requirement", "comment",
        "discussion", "meeting", "mom",
        "decision", "conversation", "description",
        "blocker", "root cause", "action item"
    )

    if any(word in text for word in detailed_content_keywords):
        return False

    analysis_keywords = (
        "compare", "comparison", "summarize",
        "summary", "overview", "progress",
        "analyze", "analyse", "prioritize",
        "priority", "priorities", "workload",
        "performance", "intervention",
        "immediate attention", "recommend"
    )

    return any(word in text for word in analysis_keywords)

def is_project_comparison_question(question):

    text = normalize_question(question)

    if not is_summary_analysis_question(question):
        return False

    if re.search(
        r"\b(assignee|assignees|employee|employees|"
        r"workload|member|members|list|each issue|"
        r"every issue|each task|every task|"
        r"all issues|all tasks|issue keys|task details)\b",
        text
    ):
        return False

    return (
        bool(re.search(r"\bprojects\b", text))
        and bool(re.search(
            r"\b(compare|comparison|progress|"
            r"progressing|intervention|overview|"
            r"summary|performance)\b",
            text
        ))
    )