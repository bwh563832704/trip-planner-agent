"""LangGraph 状态定义"""

from typing import TypedDict, Optional, Annotated
from ..models.schemas import TripRequest, TripPlan


def merge_dicts(left: Optional[dict], right: Optional[dict]) -> dict:
    """合并两个字典 (用于并行节点的 errors 合并)"""
    l = left or {}
    r = right or {}
    return {**l, **r}


class TripPlanningState(TypedDict):
    """旅行规划工作流共享状态"""

    request: TripRequest
    """原始旅行请求"""

    attractions: str
    """景点搜索结果 (JSON 字符串)"""

    weather: str
    """天气查询结果 (JSON 字符串)"""

    hotels: str
    """酒店搜索结果 (JSON 字符串)"""

    restaurants: str
    """餐厅搜索结果 (JSON 字符串)"""

    plan: Optional[TripPlan]
    """最终行程计划"""

    errors: Annotated[Optional[dict], merge_dicts]
    """错误信息 (支持并行节点合并)"""
