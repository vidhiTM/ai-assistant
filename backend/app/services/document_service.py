from bs4 import BeautifulSoup


def extract_document_text(content):

    if not isinstance(content, str):
        return ""

    if not content.strip():
        return ""

    soup = BeautifulSoup(content, "html.parser")

    for tag in soup(["script", "style"]):
        tag.decompose()

    return soup.get_text(separator=" ", strip=True)


def prepare_project_documents(documents, project_id):

    prepared_documents = []

    for document in documents:

        if str(document.get("project_id")) != str(project_id):
            raise ValueError("Document project mismatch")

        text = extract_document_text(
            document.get("content")
        )

        if not text:
            continue

        prepared_documents.append({
            "document_id": str(document["id"]),
            "project_id": str(project_id),
            "title": document.get("title") or "Untitled",
            "visibility": document.get("visibility") or "unknown",
            "updated_at": document.get("updated_at") or "",
            "text": text
        })

    return prepared_documents