"""Embedding 模型封装

复用 LLM 配置的 API Key 和 Base URL，使用 OpenAI 兼容的 Embedding 接口。
采用单例模式，避免重复初始化。
"""

import os
from langchain_openai import OpenAIEmbeddings
from ...config import get_settings

# 全局 Embedding 实例
_embedding_instance = None


def get_embedding_model() -> OpenAIEmbeddings:
    """
    获取 Embedding 模型实例 (单例模式)

    复用 LLM 的 API Key 和 Base URL，使用 OpenAI 兼容的 Embedding 接口。
    默认使用 text-embedding-3-small 模型（性价比高）。

    Returns:
        OpenAIEmbeddings 实例
    """
    global _embedding_instance

    if _embedding_instance is None:
        settings = get_settings()

        # 复用 LLM 配置
        api_key = os.getenv("LLM_API_KEY") or settings.llm_api_key
        base_url = os.getenv("LLM_BASE_URL") or settings.llm_base_url
        # 部分服务商的 embedding 模型名不同，允许通过环境变量覆盖
        model = os.getenv("EMBEDDING_MODEL", "text-embedding-3-small")

        if not api_key:
            raise ValueError("LLM API Key 未配置，无法初始化 Embedding 模型")

        _embedding_instance = OpenAIEmbeddings(
            model=model,
            api_key=api_key,
            base_url=base_url,
            # 部分国产模型需要调整维度
            # dimensions=1536,  # text-embedding-3-small 默认维度
        )

        print(f"[OK] Embedding 模型初始化成功")
        print(f"   模型: {model}")
        print(f"   Base URL: {base_url}")

    return _embedding_instance


def reset_embedding():
    """重置 Embedding 实例（用于测试或重新配置）"""
    global _embedding_instance
    _embedding_instance = None
