"""LLM 服务模块 - 基于 LangChain ChatOpenAI"""

import os
from langchain_openai import ChatOpenAI
from ..config import get_settings

# 全局LLM实例
_llm_instance = None


def get_llm() -> ChatOpenAI:
    """
    获取 LLM 实例 (单例模式)

    Returns:
        ChatOpenAI 实例
    """
    global _llm_instance

    if _llm_instance is None:
        settings = get_settings()

        # 优先从环境变量读取，其次从 settings 读取
        api_key = os.getenv("LLM_API_KEY") or settings.llm_api_key
        base_url = os.getenv("LLM_BASE_URL") or settings.llm_base_url
        model = os.getenv("LLM_MODEL_ID") or settings.llm_model

        if not api_key:
            raise ValueError("LLM API Key 未配置，请设置 LLM_API_KEY 环境变量")

        _llm_instance = ChatOpenAI(
            model=model,
            api_key=api_key,
            base_url=base_url,
            temperature=0.7,
            max_tokens=4096,
        )

        print(f"[OK] LLM 服务初始化成功")
        print(f"   模型: {model}")
        print(f"   Base URL: {base_url}")

    return _llm_instance
