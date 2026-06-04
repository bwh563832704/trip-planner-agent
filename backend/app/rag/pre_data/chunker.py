"""旅游攻略文本分块策略

针对旅游攻略 PDF 的特点设计分块策略：
1. 使用递归字符分割，优先保留段落和句子完整性
2. 每个 chunk 继承原始文档的元数据（城市、地区）
3. chunk 大小适中（512 tokens），保留足够的上下文信息
4. 添加前导上下文（城市名 + 地区），增强检索效果
"""

from typing import List
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


class TravelGuideChunker:
    """旅游攻略文本分块器"""

    def __init__(
        self,
        chunk_size: int = 1024,
        chunk_overlap: int = 150,
        separators: List[str] = None,
    ):
        """
        初始化分块器

        Args:
            chunk_size: 每个 chunk 的最大 token 数
            chunk_overlap: 相邻 chunk 之间的重叠 token 数
            separators: 分隔符列表（按优先级排序）
        """
        # 旅游攻略的分隔符优先级：
        # 1. 段落分隔（\n\n）- 保留段落完整性
        # 2. 换行（\n）
        # 3. 中文句号（。）- 句子边界
        # 4. 英文句号+空格
        # 5. 空格
        # 6. 字符级别（兜底）
        # ⚠️ 不要用中文逗号作为分隔符，会把句子切得太碎
        if separators is None:
            separators = [
                "\n\n",      # 段落（优先保持完整）
                "\n",        # 换行
                "。",        # 中文句号（句子边界）
                ". ",        # 英文句号+空格
                " ",         # 空格
                "",          # 字符级别（最后兜底）
            ]

        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=separators,
            length_function=len,  # 使用字符长度（中文场景下 token ≈ 字符）
            is_separator_regex=False,
        )

    def _enrich_chunk_metadata(self, chunk: Document) -> Document:
        """增强 chunk 的元数据，添加前导上下文

        在 page_content 开头添加城市和地区信息，帮助检索器更好地匹配。
        """
        city = chunk.metadata.get("city", "")
        region = chunk.metadata.get("region", "")

        # 构建前导上下文
        prefixes = []
        if region and region != "全国":
            prefixes.append(f"【{region}】")
        if city and city != "全国" and city != "未知":
            prefixes.append(f"【{city}】")

        if prefixes:
            prefix = "".join(prefixes)
            enriched_content = f"{prefix}\n{chunk.page_content}"
            return Document(page_content=enriched_content, metadata=chunk.metadata)

        return chunk

    def split(self, documents: List[Document]) -> List[Document]:
        """对文档列表进行分块

        Args:
            documents: 原始 Document 列表

        Returns:
            分块后的 Document 列表
        """
        print(f"[分块] 开始处理 {len(documents)} 个文档...")

        # 使用 RecursiveCharacterTextSplitter 分块
        chunks = self.splitter.split_documents(documents)

        # 增强每个 chunk 的元数据和内容
        enriched_chunks = []
        for i, chunk in enumerate(chunks):
            # 添加 chunk 序号信息到元数据
            chunk.metadata["chunk_index"] = i
            # 增强内容（添加城市前缀）
            enriched_chunk = self._enrich_chunk_metadata(chunk)
            enriched_chunks.append(enriched_chunk)

        print(f"[分块] 完成：{len(documents)} 个文档 → {len(enriched_chunks)} 个 chunk")
        return enriched_chunks

    def split_single(self, document: Document) -> List[Document]:
        """对单个文档分块"""
        return self.split([document])
