import os

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool

from app.schemas import ChatRequest

from app.services.pdf_service import extract_pdf_text
from app.services.chunk_service import create_chunks
from app.services.rag_service import generate_answer

from app.services.vector_service import (
    store_chunks,
    search_chunks,
    get_total_chunks
)

from app.services.vector_service import (
    get_uploaded_documents,
    document_exists,
    delete_document
)

from fastapi import Header, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import httpx
import re

from app.schemas import ProjectChatRequest

from app.services.project_ai_service import (
    build_project_context,
    generate_project_answer
)

from app.services.project_rag_service import (
    generate_hybrid_answer,
    LLMDisabledError
)

from app.schemas import WorkspaceChatRequest

from app.services.workspace_rag_service import (
    generate_workspace_answer
)

app = FastAPI(
    title="AI Document Assistant",
    version="1.0.0"
)

security = HTTPBearer()

def require_pdf_demo_enabled():

    if os.getenv(
        "ENABLE_PDF_DEMO",
        "false"
    ).lower() != "true":

        raise HTTPException(
            status_code=404,
            detail="Endpoint unavailable"
        )


# CORS configuration

allowed_origins = [
    origin.strip()
    for origin in os.getenv(
        "NAVIK_ALLOWED_ORIGINS",
        "http://localhost:3000,"
        "http://127.0.0.1:3000,"
        "http://localhost:3001,"
        "http://127.0.0.1:3001"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Workspace-Slug"
    ]
)


MAX_FILE_SIZE = 10 * 1024 * 1024


# Root API

@app.get("/")
def root():

    return {
        "message": "Welcome to AI Document Assistant"
    }


# Health check API

@app.get("/health")
def health_check():

    return {
        "status": "healthy"
    }


# PDF upload API

@app.post("/upload", dependencies=[Depends(require_pdf_demo_enabled)])
async def upload_pdf(file: UploadFile = File(...)):

    # Validate file extension

    if not file.filename or not file.filename.lower().endswith(".pdf"):

        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed"
        )

    # Read file content

    file_content = await file.read(MAX_FILE_SIZE + 1)

    # Validate file size

    if len(file_content) > MAX_FILE_SIZE:

        raise HTTPException(
            status_code=413,
            detail="File size must not exceed 10 MB"
        )

    # Validate PDF signature

    if not file_content.startswith(b"%PDF-"):

        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file"
        )


    # Check duplicate document

    if await run_in_threadpool(document_exists, file.filename):

        raise HTTPException(
            status_code=409,
            detail="This document has already been uploaded"
        )

    # Extract PDF text

    try:

        pages = await run_in_threadpool(
            extract_pdf_text,
            file_content
        )

    except Exception:

        raise HTTPException(
            status_code=422,
            detail="Unable to read PDF file"
        )

    # Check readable text

    if not any(page["text"] for page in pages):

        raise HTTPException(
            status_code=422,
            detail="No readable text found in PDF"
        )

    # Create text chunks

    chunks = await run_in_threadpool(
        create_chunks,
        pages,
        file.filename
    )

    # Generate embeddings and store in ChromaDB

    try:

        stored_chunks = await run_in_threadpool(
            store_chunks,
            chunks
        )

    except Exception as error:

        print("Vector storage error:", error)

        raise HTTPException(
            status_code=503,
            detail="Unable to process and store document"
        )

    # Return upload response

    return {
        "message": "PDF uploaded and indexed successfully",
        "filename": file.filename,
        "total_pages": len(pages),
        "total_chunks": len(chunks),
        "stored_chunks": stored_chunks
    }


# Database statistics API

@app.get("/stats", dependencies=[Depends(require_pdf_demo_enabled)])
def get_stats():

    return {
        "total_stored_chunks": get_total_chunks()
    }


# Semantic search API

@app.get("/search", dependencies=[Depends(require_pdf_demo_enabled)])
def search_documents(question: str, top_k: int = 3):

    if not question.strip():

        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty"
        )

    if not 1 <= top_k <= 10:

        raise HTTPException(
            status_code=400,
            detail="top_k must be between 1 and 10"
        )

    try:

        results = search_chunks(
            question,
            top_k
        )

    except Exception as error:

        print("Search error:", error)

        raise HTTPException(
            status_code=503,
            detail="Unable to search documents"
        )

    return {
        "question": question,
        "total_results": len(results),
        "results": results
    }


# RAG Chat API

@app.post("/chat", dependencies=[Depends(require_pdf_demo_enabled)])
def chat(request: ChatRequest):

    question = request.question.strip()

    if not question:

        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty"
        )

    try:

        result = generate_answer(
            question,
            request.top_k
        )

        return result

    except Exception as error:

        print("Chat error:", error)

        raise HTTPException(
            status_code=503,
            detail="Unable to generate answer. Please try again."
        )


@app.get("/documents", dependencies=[Depends(require_pdf_demo_enabled)])
def list_documents():

    return {
        "documents": get_uploaded_documents()
    }


@app.delete("/documents", dependencies=[Depends(require_pdf_demo_enabled)])
def remove_document(filename: str):

    deleted_chunks = delete_document(filename)

    if deleted_chunks == 0:

        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    return {
        "message": "Document deleted successfully",
        "filename": filename,
        "deleted_chunks": deleted_chunks
    }


@app.post("/project-chat")
def project_chat(
    request: ProjectChatRequest,
    x_workspace_slug: str = Header(...),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    question = request.question.strip()
    project_id = request.project_id.strip()
    workspace_slug = x_workspace_slug.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty"
        )

    if len(question) > 2000:
        raise HTTPException(
            status_code=400,
            detail="Question is too long"
        )

    if not re.fullmatch(
        r"[a-zA-Z0-9_-]+",
        project_id
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid project ID"
        )

    if not re.fullmatch(
        r"[a-zA-Z0-9_-]+",
        workspace_slug
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid workspace slug"
        )

    token = credentials.credentials.strip()

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Token is required"
        )

    try:

        return generate_hybrid_answer(
            token,
            workspace_slug,
            project_id,
            question
        )

    except LLMDisabledError:

        raise HTTPException(
            status_code=503,
            detail=(
                "Advanced AI features are currently disabled. "
                "You can still ask about project counts, "
                "task statistics and task details."
            )
        )

    except PermissionError:

        raise HTTPException(
            status_code=403,
            detail="Workspace or project access denied"
        )

    except httpx.HTTPStatusError as error:

        status = error.response.status_code

        if status in (401, 403, 404):

            raise HTTPException(
                status_code=status,
                detail="Project access denied or unavailable"
            )

        raise HTTPException(
            status_code=502,
            detail="Navik API request failed"
        )

    except httpx.TimeoutException:

        raise HTTPException(
            status_code=504,
            detail="Navik API request timed out"
        )

    except httpx.RequestError:

        raise HTTPException(
            status_code=502,
            detail="Unable to connect to Navik API"
        )

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Unable to generate project answer"
        )


@app.post("/workspace-chat")
def workspace_chat(
    request: WorkspaceChatRequest,
    x_workspace_slug: str = Header(...),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    question = request.question.strip()
    workspace_slug = x_workspace_slug.strip()
    token = credentials.credentials.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty"
        )

    if len(question) > 2000:
        raise HTTPException(
            status_code=400,
            detail="Question is too long"
        )

    if not re.fullmatch(
        r"[a-zA-Z0-9_-]+",
        workspace_slug
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid workspace slug"
        )

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Token is required"
        )

    try:

        return generate_workspace_answer(
            token,
            workspace_slug,
            question
        )

    except LLMDisabledError:

        raise HTTPException(
            status_code=503,
            detail=(
                "Advanced AI features are currently disabled. "
                "You can still ask about project counts, "
                "task statistics and task details."
            )
        )

    except PermissionError:

        raise HTTPException(
            status_code=403,
            detail="Workspace access denied"
        )

    except httpx.HTTPStatusError as error:

        status = error.response.status_code

        if status in (401, 403, 404):

            raise HTTPException(
                status_code=status,
                detail="Workspace access denied or unavailable"
            )

        raise HTTPException(
            status_code=502,
            detail="Navik API request failed"
        )

    except httpx.TimeoutException:

        raise HTTPException(
            status_code=504,
            detail="Navik API request timed out"
        )

    except httpx.RequestError:

        raise HTTPException(
            status_code=502,
            detail="Unable to connect to Navik API"
        )

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Unable to generate workspace answer"
        )