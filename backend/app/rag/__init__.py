"""RAG (Retrieval-Augmented Generation) 模块

旅游攻略检索增强生成系统：
- 从 PDF 攻略文档构建向量索引
- 支持 Embedding + BM25 混合检索
- 为行程规划提供攻略参考信息
"""

from .chain.rag_chain import TravelGuideRAG

__all__ = ["TravelGuideRAG"]
