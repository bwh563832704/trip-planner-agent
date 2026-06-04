"""多智能体旅行规划系统 - 基于 LangGraph + LangChain"""

from ..models.schemas import TripRequest, TripPlan
from ..graph.workflow import trip_graph


class MultiAgentTripPlanner:

    def __init__(self):
        print("[初始化] 开始初始化行程规划智能体旅行规划系统...")

        self.graph = trip_graph

        print("[OK] 行程规划智能体系统初始化成功")
        print("   使用 LangGraph + LangChain 架构")
        print("   4 个 api: 景点搜索 || 天气查询 || 酒店推荐 (并行) -> 行程规划")

    async def plan_trip(self, request: TripRequest) -> TripPlan:
        """

        执行流程:
        1. 并行调用景点搜索、天气查询、酒店推荐、餐厅推荐四个api
        2. 四个 api 都调用后，将返回值汇聚到行程规划 Agent
        3. 行程规划 Agent 综合所有信息生成最终计划

        Args:
            request: 旅行请求

        Returns:
            旅行计划
        """
        try:
            print(f"\n{'='*60}")
            print(f"[开始] 行程规划智能体开始规划旅行...")
            print(f"目的地: {request.city}")
            print(f"日期: {request.start_date} 至 {request.end_date}")
            print(f"天数: {request.travel_days}天")
            print(f"偏好: {', '.join(request.preferences) if request.preferences else '无'}")
            print(f"{'='*60}\n")

            # 构建初始状态并调用 LangGraph
            initial_state = {
                "request": request,
                "attractions": "",
                "weather": "",
                "hotels": "",
                "restaurants": "",
                "plan": None,
                "errors": {},
            }

            result = await self.graph.ainvoke(initial_state)

            # 获取最终计划
            trip_plan = result.get("plan")

            # 检查是否有错误
            errors = result.get("errors") or {}
            if errors:
                print(f"[提示] 执行过程中有以下问题:")
                for key, msg in errors.items():
                    print(f"   - {key}: {msg}")

            if trip_plan is None:
                from ..graph.nodes import _create_fallback_plan
                print("[警告] 未生成有效计划，使用备用方案")
                trip_plan = _create_fallback_plan(request)
            else:
                print(f"{'='*60}")
                print(f"[完成] 旅行计划生成成功!")
                print(f"{'='*60}\n")

            return trip_plan

        except Exception as e:
            print(f"[错误] 生成旅行计划失败: {str(e)}")
            import traceback
            traceback.print_exc()

            from ..graph.nodes import _create_fallback_plan
            return _create_fallback_plan(request)


# 全局多智能体系统实例
_multi_agent_planner = None


def get_trip_planner_agent() -> MultiAgentTripPlanner:
    """获取多智能体旅行规划系统实例 (单例模式)"""
    global _multi_agent_planner

    if _multi_agent_planner is None:
        _multi_agent_planner = MultiAgentTripPlanner()

    return _multi_agent_planner
