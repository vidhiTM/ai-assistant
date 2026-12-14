import os
import httpx
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

NAVIK_API_BASE_URL = os.getenv("NAVIK_API_BASE_URL")


def get_projects(token: str, workspace_slug: str):

    headers = {
        "Authorization": f"Bearer {token}",
        "X-Workspace-Slug": workspace_slug,
        "Accept": "application/json"
    }

    response = httpx.get(
        f"{NAVIK_API_BASE_URL}/projects",
        headers=headers,
        timeout=30.0
    )

    response.raise_for_status()

    return response.json()


def get_project_data(
    token: str,
    workspace_slug: str,
    endpoint: str,
    params=None
):
    headers = {
        "Authorization": f"Bearer {token}",
        "X-Workspace-Slug": workspace_slug,
        "Accept": "application/json"
    }

    response = httpx.get(
        f"{NAVIK_API_BASE_URL}/{endpoint}",
        headers=headers,
        params=params,
        timeout=30.0
    )

    response.raise_for_status()

    return response.json()


def get_project_details(token, workspace_slug, project_id):
    return get_project_data(
        token, workspace_slug,
        f"projects/{project_id}"
    )


def get_project_issues(token, workspace_slug, project_id):
    return get_project_data(
        token, workspace_slug,
        f"projects/{project_id}/issues"
    )


def get_project_members(token, workspace_slug, project_id):
    return get_project_data(
        token, workspace_slug,
        f"projects/{project_id}/members"
    )


def get_project_sprints(token, workspace_slug, project_id):
    return get_project_data(
        token, workspace_slug,
        f"projects/{project_id}/sprints"
    )


def get_project_documents(token, workspace_slug, project_id):
    return get_project_data(
        token, workspace_slug,
        f"projects/{project_id}/documents"
    )


def get_all_paginated_data(token, workspace_slug, endpoint):
    all_items = []
    page = 1

    while True:
        response = get_project_data(
            token,
            workspace_slug,
            endpoint,
            params={"page": page}
        )

        all_items.extend(response["data"])

        pagination = response.get("pagination")

        if not pagination:
            break

        if page >= pagination["last_page"]:
            break

        page += 1

    return all_items