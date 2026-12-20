import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import chromadb
import numpy as np
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.ai_energy import KnowledgeDocument


class OfflineHashEmbeddingFunction:
    """Fast deterministic 384-dim L2-normalized embedding function for ChromaDB offline/fallback mode."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    def name(self) -> str:
        return "ev_aggregator_hashing_384"

    def __call__(self, input: List[str]) -> List[List[float]]:
        vectors: List[List[float]] = []
        for text in input:
            vec = np.zeros(self.dim, dtype=np.float32)
            tokens = re.findall(r"[a-z0-9\u0900-\u097f\u0c80-\u0cff]+", text.lower())
            grams = tokens + [f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)]
            for tok in grams:
                idx = int(hashlib.blake2b(tok.encode("utf-8"), digest_size=4).hexdigest(), 16) % self.dim
                vec[idx] += 1.0
            norm = float(np.linalg.norm(vec))
            if norm > 0:
                vec = vec / norm
            vectors.append(vec.tolist())
        return vectors

    def embed_documents(self, input: List[str]) -> List[List[float]]:
        return self.__call__(input)

    def embed_query(self, input: List[str]) -> List[List[float]]:
        return self.__call__(input)


def _extract_text(file_path: Path) -> str:
    ext = file_path.suffix.lower()
    if ext in {".md", ".txt"}:
        return file_path.read_text(encoding="utf-8", errors="ignore")
    if ext == ".pdf":
        reader = PdfReader(str(file_path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    return ""


def _chunk_text(text: str, chunk_size: int = 1100) -> List[str]:
    """Keep short Markdown sections together, including the heading and whole words."""
    sections = re.split(r"(?m)(?=^## )", text)
    chunks = []
    for section in sections:
        body = section.strip()
        if not body:
            continue
        if not chunks and body.startswith("# ") and len(body.splitlines()) == 1 and len(sections) > 1:
            continue
        while len(body) > chunk_size:
            pos = body.rfind(" ", chunk_size // 2, chunk_size)
            if pos == -1:
                pos = chunk_size
            chunks.append(body[:pos].strip())
            body = body[pos:].strip()
        chunks.append(body)
    return chunks


class KnowledgeVectorStore:
    """Manages ChromaDB persistent vector collection for EV Aggregator RAG."""

    COLLECTION_NAME = "ev_aggregator_knowledge_sections_v2"

    def __init__(self) -> None:
        self.persist_dir = Path(settings.CHROMA_PERSIST_DIR)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(path=str(self.persist_dir))
        self._embed_fn = OfflineHashEmbeddingFunction()
        if settings.RAG_EMBEDDINGS == "semantic":
            try:
                from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

                self._embed_fn = SentenceTransformerEmbeddingFunction(model_name=settings.EMBEDDING_MODEL)
                self.COLLECTION_NAME += (
                    "_semantic_" + hashlib.sha256(settings.EMBEDDING_MODEL.encode()).hexdigest()[:8]
                )
            except Exception:
                import logging

                logging.getLogger(__name__).warning("Semantic model unavailable. Using offline retrieval.")
        self._collection = self._client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            embedding_function=self._embed_fn,
            metadata={"hnsw:space": "cosine"},
        )

    def ingest_directory(self, db: Session | None = None) -> int:
        kb_dir = Path(settings.KNOWLEDGE_BASE_DIR)
        if not kb_dir.exists():
            return 0

        total_chunks = 0
        files = sorted(
            [p for p in kb_dir.iterdir() if p.is_file() and p.suffix.lower() in {".md", ".txt", ".pdf"}]
        )
        active_ids = set()
        for f in files:
            text = _extract_text(f)
            chunks = _chunk_text(text)
            if not chunks:
                continue
            title = re.sub(r"^\d+_", "", f.stem).replace("_", " ").title()
            ids = []
            docs = []
            metas = []
            for idx, ch in enumerate(chunks):
                digest = hashlib.md5(f"{f.name}:{idx}".encode("utf-8")).hexdigest()[:12]
                ids.append(f"{f.name}#{idx}#{digest}")
                docs.append(ch)
                metas.append({"source": f.name, "title": title, "chunk_index": idx})

            self._collection.upsert(ids=ids, documents=docs, metadatas=metas)
            active_ids.update(ids)
            total_chunks += len(chunks)

            if db is not None:
                doc_rec = db.query(KnowledgeDocument).filter(KnowledgeDocument.filename == f.name).first()
                if not doc_rec:
                    doc_rec = KnowledgeDocument(
                        filename=f.name,
                        title=title,
                        file_type=f.suffix.lstrip("."),
                        chunk_count=len(chunks),
                        indexed_at=datetime.now(timezone.utc),
                    )
                    db.add(doc_rec)
                else:
                    doc_rec.chunk_count = len(chunks)
                    doc_rec.indexed_at = datetime.now(timezone.utc)
        obsolete = set(self._collection.get(include=[])["ids"]) - active_ids
        if obsolete:
            self._collection.delete(ids=sorted(obsolete))
        if db is not None:
            db.commit()
        return total_chunks

    def search(self, query: str, top_k: int = 3) -> List[Dict[str, Any]]:
        if self._collection.count() == 0:
            self.ingest_directory()
        if self._collection.count() == 0:
            return []
        res = self._collection.query(query_texts=[query], n_results=min(top_k, self._collection.count()))
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]
        results: List[Dict[str, Any]] = []
        for doc, meta, dist in zip(docs, metas, dists):
            results.append(
                {
                    "source": meta.get("source", "knowledge_base"),
                    "title": meta.get("title", "EV Knowledge Base"),
                    "content": doc,
                    "similarity": round(max(0.0, 1.0 - float(dist)), 3),
                }
            )
        return results


_store_instance: KnowledgeVectorStore | None = None


def get_vector_store() -> KnowledgeVectorStore:
    global _store_instance
    if _store_instance is None:
        _store_instance = KnowledgeVectorStore()
    return _store_instance
