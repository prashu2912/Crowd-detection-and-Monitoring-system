"""Module 4: RAG Knowledge System."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

KNOWLEDGE_DIR = Path(__file__).resolve().parent / "knowledge"
CHROMA_DIR = Path(__file__).resolve().parent / "chroma_db"


@dataclass
class RetrievedChunk:
    content: str
    source: str
    score: float


def _chunk_text(text: str, chunk_size: int = 400, overlap: int = 80) -> list[str]:
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])
        if chunk.strip():
            chunks.append(chunk)
        start += chunk_size - overlap
    return chunks


def _load_documents() -> list[tuple[str, str]]:
    docs = []
    for path in KNOWLEDGE_DIR.glob("*.md"):
        content = path.read_text(encoding="utf-8")
        content = re.sub(r"^#+\s*", "", content, flags=re.MULTILINE)
        docs.append((path.stem, content))
    return docs


class RAGKnowledgeSystem:
    """Retrieve relevant safety knowledge using embeddings + ChromaDB."""

    def __init__(self):
        self._collection = None
        self._embedding_fn = None
        self._initialized = False

    def _get_embedding_fn(self):
        if self._embedding_fn is None:
            from chromadb.utils import embedding_functions

            self._embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
                model_name="all-MiniLM-L6-v2"
            )
        return self._embedding_fn

    def initialize(self, force_reindex: bool = False) -> int:
        if self._initialized and not force_reindex:
            return 0

        try:
            import chromadb

            client = chromadb.PersistentClient(path=str(CHROMA_DIR))

            if force_reindex:
                try:
                    client.delete_collection("safety_knowledge")
                except Exception:
                    pass

            self._collection = client.get_or_create_collection(
                name="safety_knowledge",
                embedding_function=self._get_embedding_fn(),
            )

            if self._collection.count() == 0 or force_reindex:
                documents = _load_documents()
                ids, texts, metadatas = [], [], []
                idx = 0
                for source, content in documents:
                    for chunk in _chunk_text(content):
                        ids.append(f"chunk_{idx}")
                        texts.append(chunk)
                        metadatas.append({"source": source})
                        idx += 1

                if texts:
                    self._collection.add(ids=ids, documents=texts, metadatas=metadatas)

            self._initialized = True
            return self._collection.count()
        except Exception:
            self._initialized = True
            self._collection = None
            return len(_load_documents())

    def _keyword_search(self, query_text: str, top_k: int = 3) -> list[RetrievedChunk]:
        """Lightweight fallback when ChromaDB/embeddings are unavailable."""
        keywords = set(query_text.lower().split())
        scored: list[tuple[float, str, str]] = []

        for source, content in _load_documents():
            for chunk in _chunk_text(content):
                words = set(chunk.lower().split())
                overlap = len(keywords & words)
                if overlap > 0:
                    scored.append((overlap / max(len(keywords), 1), chunk, source))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [
            RetrievedChunk(content=c, source=s, score=round(sc, 3))
            for sc, c, s in scored[:top_k]
        ]

    def query(self, query_text: str, top_k: int = 3) -> list[RetrievedChunk]:
        if not self._initialized:
            self.initialize()

        if self._collection is None:
            return self._keyword_search(query_text, top_k)

        results = self._collection.query(query_texts=[query_text], n_results=top_k)

        chunks = []
        if results and results["documents"]:
            for i, doc in enumerate(results["documents"][0]):
                meta = results["metadatas"][0][i] if results["metadatas"] else {}
                dist = results["distances"][0][i] if results["distances"] else 0
                score = max(0, 1 - dist)
                chunks.append(
                    RetrievedChunk(
                        content=doc,
                        source=meta.get("source", "unknown"),
                        score=round(score, 3),
                    )
                )
        return chunks or self._keyword_search(query_text, top_k)

    def build_context(self, crowd_state: dict, rl_action: str) -> str:
        query = (
            f"Crowd safety for {crowd_state.get('zone', 'zone')}: "
            f"{crowd_state.get('people', 0)} people, "
            f"{crowd_state.get('density_pct', 0)}% density, "
            f"{crowd_state.get('risk_level', 'LOW')} risk, "
            f"recommended action {rl_action}"
        )
        chunks = self.query(query, top_k=3)
        if not chunks:
            return "No specific procedures retrieved."

        parts = []
        for c in chunks:
            parts.append(f"[{c.source}] {c.content}")
        return "\n\n".join(parts)


_rag_instance: RAGKnowledgeSystem | None = None


def get_rag() -> RAGKnowledgeSystem:
    global _rag_instance
    if _rag_instance is None:
        _rag_instance = RAGKnowledgeSystem()
    return _rag_instance
