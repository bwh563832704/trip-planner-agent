"""RAG 服务模块 - 旅游攻略检索服务

提供单例模式的 RAG 服务，类似 llm_service 的初始化形式。

使用方式：
    from ..services.rag_service import get_rag_service

    rag = get_rag_service()
    results = rag.search("北京 故宫 美食")
    # 或
    guide_text = rag.query(city="北京", query="故宫 美食")
"""

import os
from typing import List, Optional

from langchain_core.documents import Document

from ..rag.chain.rag_chain import TravelGuideRAG
from ..rag.pre_data.processor import TravelGuideProcessor

# 全局 RAG 实例
_rag_instance = None


def get_rag_service() -> TravelGuideRAG:
    """
    获取 RAG 服务实例 (单例模式)

    首次调用时自动检查索引是否存在，不存在则尝试构建。

    Returns:
        TravelGuideRAG 实例
    """
    global _rag_instance

    if _rag_instance is None:
        _init_rag()

    return _rag_instance


def _init_rag():
    """初始化 RAG 服务"""
    global _rag_instance

    print("[初始化] 开始初始化 RAG 服务...")

    # 检查索引是否存在
    processor = TravelGuideProcessor()
    stats = processor.get_stats()

    if not stats["chroma_exists"] or not stats["bm25_exists"]:
        print("[RAG] 索引不存在，开始构建...")
        print(f"  持久化目录: {stats['persist_dir']}")

        # 检查是否有 PDF 数据
        import glob
        pdf_dir = os.path.join(os.path.dirname(__file__), "..", "..", "pdf_data")
        pdf_files = glob.glob(os.path.join(pdf_dir, "**", "*.pdf"), recursive=True)

        if not pdf_files:
            print(f"[警告] 未找到 PDF 文件，请确认 pdf_data 目录存在")
            print(f"  查找路径: {pdf_dir}")
            # 创建一个空的 RAG 实例（后续搜索会返回空结果）
            _rag_instance = TravelGuideRAG()
            return

        print(f"[RAG] 发现 {len(pdf_files)} 个 PDF 文件")

        # 构建索引
        try:
            processor.build_index()
            print("[RAG] 索引构建完成")
        except Exception as e:
            print(f"[警告] 索引构建失败: {e}")
            print("  RAG 功能将不可用，请检查配置和依赖")
            _rag_instance = TravelGuideRAG()
            return
    else:
        print(f"[RAG] 索引已存在 ({stats['total_chunks']} 个 chunk)")

    # 创建 RAG 实例
    _rag_instance = TravelGuideRAG()
    print("[OK] RAG 服务初始化成功")


def search_travel_guides(
    city: str,
    query: str = "",
    top_k: int = 5,
) -> str:
    """
    便捷的检索函数 - 检索并格式化攻略信息

    Args:
        city: 城市名，如 "北京"
        query: 额外查询条件，如 "故宫 美食"
        top_k: 返回结果数量

    Returns:
        格式化后的攻略文本（可直接注入 Prompt）
    """
    try:
        rag = get_rag_service()
        return rag.query(city=city, query=query, top_k=top_k)
    except Exception as e:
        print(f"[警告] RAG 检索失败: {e}")
        return "（攻略检索暂时不可用）"
