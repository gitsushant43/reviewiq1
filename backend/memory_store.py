"""
memory_store.py
Stores and retrieves codebase patterns using ChromaDB.
Gives Claude context about how THIS repo writes code.
"""

import hashlib
import chromadb
from chromadb.utils import embedding_functions


_client = None
_collection = None


def _get_collection():
    global _client, _collection
    if _collection is None:
        _client = chromadb.PersistentClient(path="./chroma_data")
        ef = embedding_functions.DefaultEmbeddingFunction()
        _collection = _client.get_or_create_collection(
            name="codebase_patterns",
            embedding_function=ef,
        )
    return _collection


def index_file(repo_name: str, file_path: str, content: str):
    """Index a source file into the vector store."""
    col = _get_collection()
    doc_id = hashlib.md5(f"{repo_name}:{file_path}".encode()).hexdigest()

    # Chunk large files into ~500 char pieces
    chunks = [content[i:i+500] for i in range(0, len(content), 500)]

    for idx, chunk in enumerate(chunks[:10]):  # cap at 10 chunks per file
        chunk_id = f"{doc_id}_{idx}"
        col.upsert(
            ids=[chunk_id],
            documents=[chunk],
            metadatas=[{
                "repo": repo_name,
                "file": file_path,
                "chunk": idx,
            }]
        )


def query_similar(query: str, repo_name: str, n_results: int = 3) -> list[dict]:
    """Find codebase patterns similar to the query."""
    col = _get_collection()

    try:
        results = col.query(
            query_texts=[query],
            n_results=n_results,
            where={"repo": repo_name},
        )
        patterns = []
        for doc, meta in zip(
            results["documents"][0],
            results["metadatas"][0]
        ):
            patterns.append({
                "file": meta.get("file", "unknown"),
                "snippet": doc,
            })
        return patterns
    except Exception:
        return []


def get_stats(repo_name: str) -> dict:
    """Return how many patterns are indexed for a repo."""
    col = _get_collection()
    try:
        result = col.get(where={"repo": repo_name})
        return {"indexed_chunks": len(result["ids"])}
    except Exception:
        return {"indexed_chunks": 0}
