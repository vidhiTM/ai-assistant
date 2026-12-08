
import os
from pathlib import Path
from dotenv import load_dotenv
from langchain_google_genai import GoogleGenerativeAIEmbeddings


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")


def get_embedding_model():

    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        raise ValueError("Google API key is missing")

    return GoogleGenerativeAIEmbeddings(
        model=os.getenv(
            "EMBEDDING_MODEL",
            "gemini-embedding-001"
        ),
        google_api_key=api_key
    )


def generate_embeddings(texts):

    model = get_embedding_model()

    return model.embed_documents(texts)


def generate_query_embedding(question):

    model = get_embedding_model()

    return model.embed_query(question)
