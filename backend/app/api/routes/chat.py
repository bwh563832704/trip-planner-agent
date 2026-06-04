"""对话API路由 - 对话式旅行规划核心接口"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

from ...models.schemas import TripPlanResponse, TripRequest
from ...agents.dialogue_agent import get_dialogue_agent
from ...agents.trip_planner_agent import get_trip_planner_agent
from ...memory.store import MemoryStore
from ...memory.database import get_db_session
from ...memory.models import Session

router = APIRouter(prefix="/chat", tags=["对话"])


# ========== 请求/响应模型 ==========

class ChatRequest(BaseModel):
    """对话请求"""
    session_id: Optional[str] = Field(default=None, description="会话ID，首次对话可不传")
    message: str = Field(..., description="用户消息", example="我想去北京玩")


class ChatResponse(BaseModel):
    """对话响应"""
    success: bool = True
    session_id: str = Field(..., description="会话ID")
    reply: str = Field(..., description="助手回复")
    action: str = Field(default="none", description="下一步动作: none|plan|modify|query")
    intent: str = Field(default="chat", description="用户意图")
    trip_info: Dict[str, Any] = Field(default_factory=dict, description="当前已收集的旅行信息")
    is_complete: bool = Field(default=False, description="信息是否已收集完整")


class PlanFromChatRequest(BaseModel):
    """从对话生成计划请求"""
    session_id: str = Field(..., description="会话ID")


# ========== 路由 ==========

@router.post(
    "/",
    response_model=ChatResponse,
    summary="对话",
    description="发送消息与旅行助手对话，助手会收集旅行信息并生成计划"
)
async def chat(request: ChatRequest, db=Depends(get_db_session)):
    """对话接口

    流程:
    1. 首次对话（无 session_id）: 创建新会话
    2. 持续对话: 分析意图、提取信息、追问缺失信息
    3. 信息完整后: 用户可要求开始规划
    """
    try:
        store = MemoryStore(db)
        agent = get_dialogue_agent()

        # 创建或获取会话
        session_id = request.session_id
        if not session_id:
            session_id = store.create_session()
            print(f"[会话] 创建新会话: {session_id}")

        # 检查会话是否存在
        session = store.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="会话不存在")

        # 调用对话 Agent
        result = await agent.chat(
            message=request.message,
            session_id=session_id,
            store=store
        )

        # 检查信息是否完整（需要全部 7 项都收集）
        trip_info = result.get("trip_info", {})
        required = ["city", "start_date", "end_date", "transportation", "accommodation"]
        prefs = trip_info.get("preferences") or []
        is_complete = (
            all(trip_info.get(f) for f in required)
            and trip_info.get("travel_days", 0) > 0
            and isinstance(prefs, list) and len(prefs) > 0
        )

        # 如果信息刚变得完整，自动更新状态
        if is_complete and trip_info.get("status") == "collecting":
            store.update_trip_context(session_id, status="ready")
            trip_info["status"] = "ready"

        return ChatResponse(
            success=True,
            session_id=session_id,
            reply=result["reply"],
            action=result.get("action", "none"),
            intent=result.get("intent", "chat"),
            trip_info=trip_info,
            is_complete=is_complete
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ 对话处理失败: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"对话处理失败: {str(e)}")


@router.post(
    "/plan",
    response_model=TripPlanResponse,
    summary="从对话生成旅行计划",
    description="当对话中收集的信息完整后，调用此接口生成旅行计划"
)
async def plan_from_chat(request: PlanFromChatRequest, db=Depends(get_db_session)):
    """从对话上下文生成旅行计划

    流程:
    1. 从 session 读取旅行信息
    2. 构造 TripRequest
    3. 调用 LangGraph 工作流生成计划
    4. 保存计划到 session
    """
    try:
        store = MemoryStore(db)

        # 获取会话
        session = store.get_session(request.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="会话不存在")

        # 获取旅行上下文
        context = store.get_trip_info(request.session_id)
        if not context or not context.get("city"):
            raise HTTPException(status_code=400, detail="旅行信息不完整，请继续对话提供更多信息")

        # 构造 TripRequest
        trip_request = TripRequest(
            city=context["city"],
            start_date=context["start_date"] or "",
            end_date=context["end_date"] or "",
            travel_days=context.get("travel_days", 1),
            transportation=context.get("transportation", "公共交通"),
            accommodation=context.get("accommodation", "经济型酒店"),
            preferences=context.get("preferences", []),
            free_text_input=context.get("free_text", "")
        )

        # 更新状态为规划中
        store.update_trip_context(request.session_id, status="planning")
        store.update_session_status(request.session_id, "planning")

        # 调用规划 Agent
        print(f"\n{'='*60}")
        print(f"📥 从对话生成旅行计划:")
        print(f"   会话: {request.session_id}")
        print(f"   城市: {trip_request.city}")
        print(f"{'='*60}\n")

        planner = get_trip_planner_agent()
        trip_plan = await planner.plan_trip(trip_request)

        # 保存计划
        from ...models.schemas import TripPlan as TripPlanSchema
        plan_dict = trip_plan.model_dump() if hasattr(trip_plan, 'model_dump') else trip_plan.dict()
        store.set_plan(request.session_id, plan_dict)

        print("✅ 旅行计划生成成功\n")

        return TripPlanResponse(
            success=True,
            message="旅行计划生成成功",
            data=trip_plan
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ 生成旅行计划失败: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"生成旅行计划失败: {str(e)}")


@router.post(
    "/modify",
    response_model=ChatResponse,
    summary="修改旅行计划",
    description="对已有的旅行计划提出修改要求"
)
async def modify_plan(request: ChatRequest, db=Depends(get_db_session)):
    """修改旅行计划

    用户可以对已有计划提出修改，系统会根据修改要求重新规划。
    """
    try:
        store = MemoryStore(db)
        agent = get_dialogue_agent()

        if not request.session_id:
            raise HTTPException(status_code=400, detail="缺少 session_id")

        # 处理修改请求
        result = await agent.handle_plan_modification(
            message=request.message,
            session_id=request.session_id,
            store=store
        )

        # 如果是修改操作，更新状态以便重新规划
        if result.get("action") == "modify":
            store.update_trip_context(request.session_id, status="ready")

        return ChatResponse(
            success=True,
            session_id=request.session_id,
            reply=result["reply"],
            action=result.get("action", "none"),
            trip_info=result.get("trip_info", {}),
            is_complete=True
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ 修改计划失败: {str(e)}")
        raise HTTPException(status_code=500, detail=f"修改计划失败: {str(e)}")


@router.get(
    "/{session_id}/history",
    summary="获取对话历史",
    description="获取指定会话的对话历史"
)
async def get_chat_history(session_id: str, db=Depends(get_db_session)):
    """获取对话历史"""
    try:
        store = MemoryStore(db)
        messages = store.get_messages(session_id)

        return {
            "success": True,
            "session_id": session_id,
            "messages": [
                {
                    "role": m.role,
                    "content": m.content,
                    "type": m.message_type,
                    "created_at": m.created_at.isoformat() if m.created_at else None
                }
                for m in messages
            ]
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取对话历史失败: {str(e)}")


@router.get(
    "/{session_id}/context",
    summary="获取旅行上下文",
    description="获取当前会话中已收集的旅行信息"
)
async def get_trip_context(session_id: str, db=Depends(get_db_session)):
    """获取旅行上下文"""
    try:
        store = MemoryStore(db)
        context = store.get_trip_info(session_id)
        plan = store.get_plan(session_id)

        return {
            "success": True,
            "session_id": session_id,
            "trip_info": context,
            "plan": plan
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取上下文失败: {str(e)}")


@router.post(
    "/{session_id}/clear",
    summary="清空对话消息",
    description="清空指定会话的对话消息，保留旅行上下文"
)
async def clear_chat_messages(session_id: str, db=Depends(get_db_session)):
    """清空对话消息"""
    try:
        store = MemoryStore(db)
        session = store.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="会话不存在")

        store.clear_messages(session_id)
        return {"success": True, "message": "对话已清空"}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"清空对话失败: {str(e)}")


@router.get(
    "/sessions",
    summary="获取会话列表",
    description="获取所有旅行规划会话列表"
)
async def get_sessions(db=Depends(get_db_session)):
    """获取所有会话列表"""
    try:
        store = MemoryStore(db)
        sessions = store.db.query(Session).order_by(Session.created_at.desc()).all()

        result = []
        for s in sessions:
            # 获取关联的上下文
            context = store.get_trip_info(s.session_id)
            plan = store.get_plan(s.session_id)

            result.append({
                "session_id": s.session_id,
                "status": s.status,
                "created_at": s.created_at.isoformat() if s.created_at else None,
                "updated_at": s.updated_at.isoformat() if s.updated_at else None,
                "city": context.get("city", "") if context else "",
                "travel_days": context.get("travel_days", 0) if context else 0,
                "has_plan": bool(plan),
            })

        return {
            "success": True,
            "sessions": result
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取会话列表失败: {str(e)}")


@router.delete(
    "/{session_id}",
    summary="删除会话",
    description="删除指定会话及其所有数据"
)
async def delete_session(session_id: str, db=Depends(get_db_session)):
    """删除会话"""
    try:
        store = MemoryStore(db)
        session = store.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="会话不存在")

        # SQLAlchemy 的 cascade delete 会自动删除关联数据
        store.db.delete(session)
        store.db.commit()

        return {"success": True, "message": "会话已删除"}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除会话失败: {str(e)}")
