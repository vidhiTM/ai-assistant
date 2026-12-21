
from collections import defaultdict


def normalize(value):
    return " ".join(str(value or "").casefold().split())


def get_projects(context, intent):

    projects = context.get("projects", [context])

    if not intent.project_names:
        return projects

    requested = {
        normalize(name)
        for name in intent.project_names
    }

    selected = []
    found = set()

    for project in projects:

        info = project.get("project", {})

        identifiers = {
            normalize(info.get("name")),
            normalize(info.get("key"))
        }

        matches = requested & identifiers

        if matches:
            selected.append(project)
            found.update(matches)

    if found != requested:
        raise ValueError(
            "One or more requested projects were not found "
            "in the accessible scope."
        )

    return selected


def matches_filters(issue, intent):

    checks = {
        "pending": issue.get("completion_status") == "incomplete",
        "completed": issue.get("completion_status") == "completed",
        "unknown": issue.get("completion_status") == "unknown",
        "overdue": issue.get("is_overdue") is True,
        "critical": normalize(issue.get("priority")) == "critical",
        "high": normalize(issue.get("priority")) == "high"
    }

    if intent.issue_type:

        if normalize(issue.get("type")) != normalize(intent.issue_type):
            return False

    if not intent.filters:
        return True

    results = [
        checks[value]
        for value in intent.filters
    ]

    if intent.filter_operator == "or":
        return any(results)

    return all(results)


def generate_analytics_answer(context, intent):

    try:
        projects = get_projects(context, intent)

    except ValueError as error:
        return str(error)

    records = []
    seen = set()

    for project in projects:

        project_name = project.get(
            "project", {}
        ).get("name") or "Project"

        for issue in project.get("issues", []):

            identity = (
                issue.get("project_id"),
                issue.get("issue_id")
            )

            if identity in seen:
                continue

            seen.add(identity)
            records.append((project_name, issue))

    selected_name = None

    if intent.assignee:

        names = {
            normalize(name): name
            for _, issue in records
            for name in issue.get("assignees", [])
        }

        requested = normalize(intent.assignee)

        matches = [
            name for name in names
            if name == requested
        ]

        if not matches:
            matches = [
                name for name in names
                if requested in name.split()
            ]

        if not matches:
            return (
                f"No assigned issues were found for "
                f"**{intent.assignee}** in the accessible scope."
            )

        if len(matches) > 1:
            return (
                "Multiple employee names match. "
                "Please specify the full name: "
                + ", ".join(names[name] for name in matches)
            )

        selected_name = matches[0]

        records = [
            (project, issue)
            for project, issue in records
            if selected_name in {
                normalize(name)
                for name in issue.get("assignees", [])
            }
        ]

    records = [
        (project, issue)
        for project, issue in records
        if matches_filters(issue, intent)
    ]

    if intent.operation == "count":

        count = len(records)

        subject = (
            f" assigned to **{intent.assignee}**"
            if intent.assignee else ""
        )

        filters = (
            f" Filters: {', '.join(intent.filters)}."
            if intent.filters else ""
        )

        return (
            f"There are **{count} matching issues**"
            f"{subject} in the accessible scope."
            f"{filters}"
        )

    if intent.operation == "list":

        if not records:
            return "No matching accessible issues were found."

        limit = intent.limit or 30

        lines = [
            f"Found **{len(records)} matching issues**.",
            "",
            "| Issue | Project | Status | Priority |",
            "|---|---|---|---|"
        ]

        for project, issue in records[:limit]:

            values = [
                issue.get("key"),
                project,
                issue.get("status"),
                issue.get("priority")
            ]

            values = [
                str(value or "Unknown")
                .replace("|", "/")
                .replace("\n", " ")
                for value in values
            ]

            lines.append(
                "| " + " | ".join(values) + " |"
            )

        if len(records) > limit:
            lines.append(
                f"\nShowing {limit} of {len(records)} issues."
            )

        return "\n".join(lines)

    if intent.operation == "workload":

        employees = defaultdict(
            lambda: {
                "total": 0,
                "pending": 0,
                "completed": 0,
                "overdue": 0,
                "unknown": 0
            }
        )

        display_names = {}
        unassigned = 0

        for _, issue in records:

            names = {
                normalize(name): name
                for name in issue.get("assignees", [])
                if normalize(name)
            }

            if not names:
                unassigned += 1

            for key, name in names.items():

                if selected_name and key != selected_name:
                    continue

                display_names[key] = name
                stats = employees[key]

                stats["total"] += 1

                status = issue.get("completion_status")

                if status == "incomplete":
                    stats["pending"] += 1

                elif status == "completed":
                    stats["completed"] += 1

                else:
                    stats["unknown"] += 1

                if issue.get("is_overdue") is True:
                    stats["overdue"] += 1

        if not employees:
            return "No employee assignments were found."

        metric = intent.workload_metric

        ranked = sorted(
            employees.items(),
            key=lambda item: (
                -item[1][metric],
                item[0]
            )
        )

        limit = intent.limit or 10

        highest = ranked[0][1][metric]

        leaders = [
            display_names[key]
            for key, stats in ranked
            if stats[metric] == highest
        ]

        lines = [
            f"**Highest {metric} workload:** "
            f"{', '.join(leaders)} ({highest} issues each).",
            "",
            "| Employee | Total | Pending | Overdue | Completed | Unknown |",
            "|---|---:|---:|---:|---:|---:|"
        ]

        for key, stats in ranked[:limit]:

            name = display_names[key].replace("|", "/")

            lines.append(
                f"| {name} | {stats['total']} | "
                f"{stats['pending']} | {stats['overdue']} | "
                f"{stats['completed']} | {stats['unknown']} |"
            )

        lines.extend([
            "",
            f"Unassigned issues: {unassigned}.",
            f"Showing {min(limit, len(ranked))} of "
            f"{len(ranked)} assigned employee names.",
            "",
            "Unknown statuses are excluded from pending counts. "
            "Shared issues count once for each assignee. "
            "Workload is based on issue counts, not effort hours. "
            "Employees are grouped by name."
        ])

        return "\n".join(lines)

    return None
