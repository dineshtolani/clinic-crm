from typing import List, Dict, Any, Optional
import asyncio
import logging
import time
from ..config import get_settings
from ..models import RAGResult

logger = logging.getLogger(__name__)
settings = get_settings()


class RAGPipeline:
    def __init__(self):
        self.collection_name = "clinic_sops"
        self._client = None
        self._collection = None
        self._ready = False
        self._initializing = False

    def _init_chromadb_sync(self):
        """Synchronous ChromaDB initialization (runs in thread pool)."""
        import chromadb
        client = chromadb.Client()
        collection = client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        # Test that embedding works by doing a dry run
        try:
            collection.count()
        except Exception:
            pass  # Model may still be downloading, that's ok
        return client, collection

    async def initialize(self):
        if self._initializing:
            return
        self._initializing = True
        try:
            loop = asyncio.get_event_loop()
            self._client, self._collection = await loop.run_in_executor(
                None, self._init_chromadb_sync
            )
            self._ready = True
            logger.info("ChromaDB initialized successfully")
        except Exception as e:
            logger.warning(f"Could not initialize ChromaDB: {e}. RAG features disabled.")
            self._client = None
            self._collection = None
            self._ready = False

    def _search_sync(self, query: str, top_k: int, filter_metadata: Optional[Dict[str, Any]]):
        """Synchronous search (runs in thread pool to avoid blocking event loop)."""
        where = filter_metadata if filter_metadata else None
        results = self._collection.query(
            query_texts=[query],
            n_results=top_k,
            where=where,
        )

        rag_results = []
        if results and results["documents"]:
            for i, doc in enumerate(results["documents"][0]):
                metadata = results["metadatas"][0][i] if results["metadatas"] else {}
                distance = results["distances"][0][i] if results["distances"] else 0
                rag_results.append(
                    RAGResult(content=doc, metadata=metadata, score=1 - distance)
                )
        return rag_results

    async def search(
        self,
        query: str,
        collection: str = "clinic_sops",
        top_k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[RAGResult]:
        if not self._ready or not self._collection:
            return []

        try:
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(
                None, self._search_sync, query, top_k, filter_metadata
            )
        except Exception as e:
            logger.error(f"RAG search error: {e}")
            return []

    async def add_document(
        self,
        content: str,
        metadata: Dict[str, Any],
        collection: str = "clinic_sops",
    ) -> bool:
        if not self._ready or not self._collection:
            return False

        try:
            doc_id = f"{metadata.get('source', 'unknown')}_{hash(content)}"
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                lambda: self._collection.add(
                    documents=[content],
                    metadatas=[metadata],
                    ids=[doc_id],
                ),
            )
            return True
        except Exception as e:
            logger.error(f"RAG add document error: {e}")
            return False

    async def get_context(
        self,
        query: str,
        max_tokens: int = 2000,
    ) -> str:
        results = await self.search(query, top_k=3)

        if not results:
            return ""

        context_parts = []
        current_tokens = 0

        for result in results:
            estimated_tokens = len(result.content) // 4
            if current_tokens + estimated_tokens > max_tokens:
                break

            context_parts.append(f"[Source: {result.metadata.get('source', 'Unknown')}]\n{result.content}")
            current_tokens += estimated_tokens

        return "\n\n---\n\n".join(context_parts)


rag_pipeline = RAGPipeline()
