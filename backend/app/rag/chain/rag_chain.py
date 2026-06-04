"""旅游攻略 RAG 链

提供高层封装：
- 检索攻略 → 格式化结果 → 返回结构化信息

使用方式：
    rag = TravelGuideRAG()
    results = rag.search("北京 历史文化 3日游")
    # 或
    results = rag.search_by_city("北京", "故宫 美食")
"""

from typing import List, Optional

from langchain_core.documents import Document

from ..retriever.hybrid import HybridRetriever


class TravelGuideRAG:
    """旅游攻略 RAG 检索器"""

    def __init__(
        self,
        persist_dir: Optional[str] = None,
        top_k: int = 5,
    ):
        """
        初始化 RAG 检索器

        Args:
            persist_dir: Chroma 持久化目录
            top_k: 默认返回结果数
        """
        self.retriever = HybridRetriever(
            persist_dir=persist_dir,
            top_k=top_k,
            embedding_weight=0.5,
            bm25_weight=0.5,
        )

    def search(self, query: str, top_k: Optional[int] = None) -> List[Document]:
        """通用检索

        Args:
            query: 查询字符串
            top_k: 返回结果数

        Returns:
            Document 列表
        """
        return self.retriever.search(query, top_k=top_k)

    def search_by_city(
        self, city: str, query: str = "", top_k: Optional[int] = None
    ) -> List[Document]:
        """按城市检索

        Args:
            city: 城市名
            query: 额外查询条件
            top_k: 返回结果数

        Returns:
            Document 列表
        """
        return self.retriever.search_by_city(city, query, top_k=top_k)

    def format_results(
        self, documents: List[Document], max_length: int = 1200
    ) -> str:
        """将检索结果格式化为字符串（用于注入 Prompt）

        Args:
            documents: Document 列表
            max_length: 最大总长度

        Returns:
            格式化后的字符串
        """
        if not documents:
            return "（未找到相关攻略信息）"

        parts = ["## 旅游攻略参考信息\n"]

        total_length = len(parts[0])
        for i, doc in enumerate(documents, 1):
            city = doc.metadata.get("city", "未知")
            region = doc.metadata.get("region", "")
            source = doc.metadata.get("filename", "未知来源")
            retriever_type = doc.metadata.get("retriever", "")

            header = f"\n--- 参考{i} [{city}]"
            if region:
                header += f" ({region})"
            header += f" [来源:{source}]"
            if retriever_type:
                header += f" [{retriever_type}]"
            header += " ---\n"

            content = doc.page_content.strip()
            # 限制单个 chunk 长度
            if len(content) > 500:
                content = content[:500] + "..."

            chunk_text = header + content + "\n"

            if total_length + len(chunk_text) > max_length:
                parts.append(f"\n...（还有 {len(documents) - i + 1} 条参考信息未展示）")
                break

            parts.append(chunk_text)
            total_length += len(chunk_text)

        return "".join(parts)

    def query(self, city: str, query: str = "", top_k: int = 5) -> str:
        """一站式查询：检索 + 格式化

        Args:
            city: 城市名
            query: 查询条件
            top_k: 返回结果数

        Returns:
            格式化后的攻略文本
        """
        docs = self.search_by_city(city, query, top_k=top_k)
        return self.format_results(docs)
