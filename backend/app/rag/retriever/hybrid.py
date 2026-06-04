"""混合检索器 - Embedding + BM25

实现思路：
1. Embedding 检索（语义匹配）：适合找意思相近但用词不同的内容
   例：用户搜"适合拍照的地方" → 匹配"摄影打卡点"

2. BM25 检索（关键词匹配）：适合精确匹配城市名、景点名
   例：用户搜"北京故宫" → 精确匹配包含"北京"和"故宫"的文档

3. RRF 融合（Reciprocal Rank Fusion）：合并两种检索的结果
   score = Σ(1 / (k + rank))  k 通常取 60
"""

import pickle
from pathlib import Path
from typing import List, Optional, Dict, Any

from langchain_core.documents import Document

from ..base.embedding import get_embedding_model


class HybridRetriever:
    """Embedding + BM25 混合检索器"""

    # RRF 融合参数
    RRF_K = 60

    def __init__(
        self,
        persist_dir: Optional[str] = None,
        top_k: int = 5,
        embedding_weight: float = 0.5,
        bm25_weight: float = 0.5,
    ):
        """
        初始化混合检索器

        Args:
            persist_dir: Chroma 持久化目录
            top_k: 返回结果数量
            embedding_weight: Embedding 检索权重 (0-1)
            bm25_weight: BM25 检索权重 (0-1)
        """
        if persist_dir is None:
            current_file = Path(__file__).resolve()
            # app/rag/retriever/ -> app/rag/ -> app/ -> backend/ -> project_root/
            project_dir = current_file.parent.parent.parent.parent.parent
            self.persist_dir = project_dir / "chroma_db"
        else:
            self.persist_dir = Path(persist_dir)

        self.top_k = top_k
        self.embedding_weight = embedding_weight
        self.bm25_weight = bm25_weight

        # Embedding 模型
        self.embedding = get_embedding_model()

        # Chroma
        self._chroma_collection = None

        # BM25
        self._bm25 = None
        self._bm25_docs = None

    def _init_chroma(self):
        """初始化 Chroma 集合"""
        import chromadb

        client = chromadb.PersistentClient(path=str(self.persist_dir))
        self._chroma_collection = client.get_collection("travel_guides")

    def _load_bm25(self):
        """加载 BM25 索引"""
        bm25_index_path = self.persist_dir / "bm25_index.pkl"
        bm25_docs_path = self.persist_dir / "bm25_docs.pkl"

        if not bm25_index_path.exists() or not bm25_docs_path.exists():
            raise FileNotFoundError(
                f"BM25 索引文件不存在，请先运行索引构建。"
                f"\n  缺失文件: {bm25_index_path} 或 {bm25_docs_path}"
            )

        with open(bm25_index_path, "rb") as f:
            self._bm25 = pickle.load(f)
        with open(bm25_docs_path, "rb") as f:
            self._bm25_docs = pickle.load(f)

    def _ensure_loaded(self):
        """确保检索资源已加载"""
        if self._chroma_collection is None:
            self._init_chroma()
        if self._bm25 is None:
            self._load_bm25()

    def _search_embedding(self, query: str, top_k: int) -> List[Document]:
        """Embedding 语义检索"""
        self._ensure_loaded()

        # 查询向量
        query_embedding = self.embedding.embed_query(query)

        # Chroma 检索
        results = self._chroma_collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )

        documents = []
        if results["documents"] and results["documents"][0]:
            for i, text in enumerate(results["documents"][0]):
                metadata = results["metadatas"][0][i] if results["metadatas"] else {}
                distance = results["distances"][0][i] if results["distances"] else 0
                # Chroma cosine distance → similarity
                score = 1 - distance

                doc = Document(
                    page_content=text,
                    metadata={
                        **metadata,
                        "embedding_score": score,
                        "retriever": "embedding",
                    },
                )
                documents.append(doc)

        return documents

    def _search_bm25(self, query: str, top_k: int) -> List[Document]:
        """BM25 关键词检索"""
        self._ensure_loaded()

        # 中文分词（与构建索引时保持一致）
        tokens = [c for c in query if self._is_meaningful_char(c)]

        # BM25 查询
        scores = self._bm25.get_scores(tokens)

        # 获取 top_k
        import numpy as np
        top_indices = np.argsort(scores)[::-1][:top_k]

        documents = []
        for idx in top_indices:
            if scores[idx] <= 0:
                continue
            doc = self._bm25_docs[idx]
            documents.append(Document(
                page_content=doc.page_content,
                metadata={
                    **doc.metadata,
                    "bm25_score": float(scores[idx]),
                    "retriever": "bm25",
                },
            ))

        return documents

    @staticmethod
    def _is_meaningful_char(c: str) -> bool:
        """判断字符是否有意义（与 processor 保持一致）"""
        if "一" <= c <= "鿿":
            return True
        if c.isalnum():
            return True
        return False

    def _rrf_fusion(
        self,
        embedding_results: List[Document],
        bm25_results: List[Document],
    ) -> List[Document]:
        """RRF 融合两种检索结果

        RRF 公式：score = Σ(1 / (k + rank))
        k=60 是常用值，用于平滑低排名文档的贡献
        """
        from collections import defaultdict

        # 记录每个文档的 RRF 分数
        doc_scores: Dict[str, float] = defaultdict(float)
        doc_map: Dict[str, Document] = {}

        # Embedding 结果打分
        for rank, doc in enumerate(embedding_results):
            doc_id = f"{doc.metadata.get('source', '')}_{doc.metadata.get('chunk_index', 0)}"
            score = self.embedding_weight * (1.0 / (self.RRF_K + rank + 1))
            doc_scores[doc_id] += score
            if doc_id not in doc_map:
                doc_map[doc_id] = doc

        # BM25 结果打分
        for rank, doc in enumerate(bm25_results):
            doc_id = f"{doc.metadata.get('source', '')}_{doc.metadata.get('chunk_index', 0)}"
            score = self.bm25_weight * (1.0 / (self.RRF_K + rank + 1))
            doc_scores[doc_id] += score
            if doc_id not in doc_map:
                doc_map[doc_id] = doc

        # 按分数排序
        sorted_docs = sorted(
            doc_scores.items(),
            key=lambda x: x[1],
            reverse=True,
        )

        # 构建最终结果
        results = []
        for doc_id, score in sorted_docs[: self.top_k]:
            doc = doc_map[doc_id]
            # 添加融合分数到元数据
            doc.metadata["rrf_score"] = score
            results.append(doc)

        return results

    def search(self, query: str, top_k: Optional[int] = None) -> List[Document]:
        """混合检索

        Args:
            query: 查询字符串
            top_k: 返回结果数量（默认使用初始化时的 top_k）

        Returns:
            Document 列表，按 RRF 分数排序
        """
        if top_k is None:
            top_k = self.top_k

        # 分别检索（取更多结果用于融合）
        fetch_k = max(top_k * 3, 20)

        print(f"[检索] 查询: '{query}'")

        # Embedding 检索
        embedding_results = self._search_embedding(query, fetch_k)
        print(f"  [Embedding] 命中 {len(embedding_results)} 条")

        # BM25 检索
        bm25_results = self._search_bm25(query, fetch_k)
        print(f"  [BM25] 命中 {len(bm25_results)} 条")

        # RRF 融合
        fused_results = self._rrf_fusion(embedding_results, bm25_results)
        print(f"  [融合] 返回 Top-{len(fused_results)}")

        return fused_results

    def search_by_city(
        self, city: str, query: str = "", top_k: Optional[int] = None
    ) -> List[Document]:
        """按城市检索（查询中已包含城市名，检索器会自动匹配）

        Args:
            city: 城市名，如 "北京"
            query: 额外查询条件，如 "美食推荐"
            top_k: 返回结果数量
        """
        if top_k is None:
            top_k = self.top_k

        # 构建查询：城市 + 查询词
        search_query = f"{city} {query}".strip()

        # 直接返回检索结果（城市信息已包含在查询中，Embedding + BM25 会自动匹配）
        return self.search(search_query, top_k=top_k)
