import os
import json
from typing import List, Any

import psycopg2
import requests
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer


DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "RAG")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "admin")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma4:e2b")


app = FastAPI()

model = None  # global placeholder


@app.on_event("startup")
def load_model():
    global model
    print("🔄 Loading embedding model...")
    model = SentenceTransformer("BAAI/bge-base-en-v1.5")
    print("✅ Model loaded")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    query: str
    limit: int = 5


def get_conn():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD if DB_PASSWORD else None,
    )


def embed_query(query: str) -> list[float]:
    emb = model.encode(
        query,
        normalize_embeddings=True  # 🔥 important
    )
    return emb.tolist()

def vector_literal(values: List[float]) -> str:
    return "[" + ",".join(f"{float(v):.8f}" for v in values) + "]"


def fetch_top_chunks(query: str, limit: int = 5) -> List[dict]:
    emb = embed_query(query)
    emb_literal = vector_literal(emb)

    sql = """
        SELECT
            content,
            chapter_number,
            book
        FROM chunks
        ORDER BY embedding <-> %s::vector
        LIMIT %s;
    """

    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, (emb_literal, limit))
            rows = cur.fetchall()
            return [
                {
                    "content": row[0],
                    "chapter_number": row[1],
                    "book": row[2],
                }
                for row in rows
            ]
    finally:
        conn.close()


def ask_ollama(query: str, chunks: List[dict]) -> str:
    context_lines = []
    for i, ch in enumerate(chunks, start=1):
        context_lines.append(
            f"[{i}] Book: {ch['book']} | Chapter: {ch['chapter_number']}\n{ch['content']}"
        )

    context = "\n\n".join(context_lines) if context_lines else "No context retrieved."

    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a helpful assistant. Answer only using the provided context. DO NOT CITE THE TEXT DIRECTLY, but rather use it to write a clear answer. Always mention when the answer is based on the retrieved passages. "
                    "If the context does not contain the answer, say you do not know."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"User question:\n{query}\n\n"
                    f"Retrieved context:\n{context}\n\n"
                    "Write a clear answer, and mention when the answer is based on the retrieved passages."
                ),
            },
        ],

    }

    response = requests.post(OLLAMA_URL, json=payload, timeout=120)
    response.raise_for_status()
    data = response.json()
    return data["message"]["content"]


@app.post("/api/chat")
def chat(req: ChatRequest):
    print("➡️ embedding...")
    chunks = fetch_top_chunks(req.query, req.limit)
    print("➡️ calling ollama...")
    answer = ask_ollama(req.query, chunks)
    
    print("✅ done")
    return {
        "answer": answer,
        "sources": chunks,
    }