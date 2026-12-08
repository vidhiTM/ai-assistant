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