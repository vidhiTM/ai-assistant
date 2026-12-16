from langchain_text_splitters import RecursiveCharacterTextSplitter


def create_chunks(pages, filename):

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200
    )

    chunks = []

    for page in pages:

        page_text = page["text"]

        if not page_text.strip():
            continue

        page_chunks = text_splitter.split_text(page_text)

        for chunk in page_chunks:

            chunks.append({
                "chunk_id": len(chunks) + 1,
                "filename": filename,
                "page_number": page["page_number"],
                "text": chunk
            })

    return chunks

def create_project_chunks(documents, workspace_id):

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200
    )

    chunks = []

    for document in documents:

        document_chunks = text_splitter.split_text(
            document["text"]
        )

        for index, chunk in enumerate(document_chunks, start=1):

            chunks.append({
                "workspace_id": str(workspace_id),
                "project_id": document["project_id"],
                "document_id": document["document_id"],
                "title": document["title"],
                "visibility": document["visibility"],
                "updated_at": document["updated_at"],
                "chunk_id": index,
                "text": chunk
            })

    return chunks