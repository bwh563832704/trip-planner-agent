"""LangGraph 工作流定义 - 旅行规划 StateGraph

工作流结构:
    START -> fan_out -> [attraction, weather, hotel, restaurant] (并行)
    [attraction, weather, hotel, restaurant] -> gather (汇聚) -> planner -> END

景点搜索、天气查询、酒店推荐、餐饮推荐四个数据收集节点并行执行（直接调用高德 API），
都完成后汇聚到行程规划节点（调用 LLM 生成最终计划）。
"""

from langgraph.graph import StateGraph, END

from .state import TripPlanningState
from .nodes import attraction_node, weather_node, hotel_node, restaurant_node, planner_node


async def _gather_node(state: TripPlanningState) -> dict:
    """汇聚节点 - 等待并行节点完成后执行

    检查并行节点的执行结果，汇总错误信息。
    """
    errors = state.get("errors") or {}
    missing = []

    if not state.get("attractions"):
        missing.append("景点信息")
    if not state.get("weather"):
        missing.append("天气信息")
    if not state.get("hotels"):
        missing.append("酒店信息")
    if not state.get("restaurants"):
        missing.append("餐厅信息")

    if missing:
        print(f"[汇聚] 警告: 缺少以下信息: {', '.join(missing)}")
    else:
        print("[汇聚] 所有信息收集完成，准备生成行程计划")

    # 汇聚节点不需要修改状态，只是等待
    return {}


async def _fan_out_node(state: TripPlanningState) -> dict:
    """分发节点 - 空操作，用于触发并行执行"""
    return {}


def _build_workflow() -> StateGraph:
    """构建旅行规划工作流"""
    workflow = StateGraph(TripPlanningState)

    # 添加节点
    workflow.add_node("fan_out", _fan_out_node)  # 空节点，用于分发
    workflow.add_node("attraction", attraction_node)
    workflow.add_node("weather", weather_node)
    workflow.add_node("hotel", hotel_node)
    workflow.add_node("restaurant", restaurant_node)
    workflow.add_node("gather", _gather_node)
    workflow.add_node("planner", planner_node)

    # 设置入口点
    workflow.set_entry_point("fan_out")

    # fan_out 分发到四个并行节点
    workflow.add_edge("fan_out", "attraction")
    workflow.add_edge("fan_out", "weather")
    workflow.add_edge("fan_out", "hotel")
    workflow.add_edge("fan_out", "restaurant")

    # 四个并行节点完成后汇聚到 gather
    workflow.add_edge("attraction", "gather")
    workflow.add_edge("weather", "gather")
    workflow.add_edge("hotel", "gather")
    workflow.add_edge("restaurant", "gather")

    # gather 后执行 planner
    workflow.add_edge("gather", "planner")

    # planner 完成后结束
    workflow.add_edge("planner", END)

    return workflow


# 编译后的工作流实例 (全局单例)
trip_graph = _build_workflow().compile()
