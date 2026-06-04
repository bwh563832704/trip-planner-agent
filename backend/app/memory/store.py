"""记忆存储操作 - 提供高层API"""

import json
import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any

from sqlalchemy.orm import Session as DBSession

from .models import Session, Message, TripContext


class MemoryStore:
    """记忆存储 - 管理会话、消息和旅行上下文"""

    def __init__(self, db: DBSession):
        self.db = db

    # ========== 会话管理 ==========

    def create_session(self, user_id: str = "anonymous") -> str:
        """创建新会话，返回 session_id"""
        session_id = str(uuid.uuid4())[:16]
        session = Session(session_id=session_id, status="active")
        self.db.add(session)

        # 同时创建空的旅行上下文
        context = TripContext(session_id=session_id)
        self.db.add(context)

        self.db.commit()
        return session_id

    def get_session(self, session_id: str) -> Optional[Session]:
        """获取会话"""
        return self.db.query(Session).filter(Session.session_id == session_id).first()

    def update_session_status(self, session_id: str, status: str):
        """更新会话状态"""
        session = self.get_session(session_id)
        if session:
            session.status = status
            session.updated_at = datetime.utcnow()
            self.db.commit()

    # ========== 消息管理 ==========

    def add_message(self, session_id: str, role: str, content: str, message_type: str = "chat") -> Message:
        """添加消息"""
        msg = Message(
            session_id=session_id,
            role=role,
            content=content,
            message_type=message_type
        )
        self.db.add(msg)
        self.db.commit()
        self.db.refresh(msg)
        return msg

    def get_messages(self, session_id: str, limit: int = 100) -> List[Message]:
        """获取会话的消息历史（按时间升序）"""
        return self.db.query(Message).filter(
            Message.session_id == session_id
        ).order_by(Message.created_at.asc()).limit(limit).all()

    def get_recent_messages(self, session_id: str, limit: int = 20) -> List[Message]:
        """获取最近的消息（用于上下文窗口）"""
        return self.db.query(Message).filter(
            Message.session_id == session_id
        ).order_by(Message.created_at.desc()).limit(limit).all()[::-1]

    def get_messages_for_llm(self, session_id: str, limit: int = 20) -> List[Dict[str, str]]:
        """获取格式化为 LLM 消息列表的历史记录"""
        messages = self.get_recent_messages(session_id, limit)
        return [{"role": m.role, "content": m.content} for m in messages]

    # ========== 旅行上下文管理 ==========

    def get_trip_context(self, session_id: str) -> Optional[TripContext]:
        """获取旅行上下文"""
        return self.db.query(TripContext).filter(TripContext.session_id == session_id).first()

    def update_trip_context(self, session_id: str, **fields) -> Optional[TripContext]:
        """更新旅行上下文字段

        支持的字段: city, start_date, end_date, travel_days, transportation,
                    accommodation, preferences, free_text, status, plan_json
        """
        context = self.get_trip_context(session_id)
        if not context:
            return None

        for key, value in fields.items():
            if hasattr(context, key):
                if key == "preferences" and isinstance(value, list):
                    setattr(context, key, json.dumps(value, ensure_ascii=False))
                elif key == "plan_json" and isinstance(value, dict):
                    setattr(context, key, json.dumps(value, ensure_ascii=False))
                else:
                    setattr(context, key, value)

        context.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(context)
        return context

    def get_trip_info(self, session_id: str) -> Dict[str, Any]:
        """获取格式化的旅行信息字典"""
        context = self.get_trip_context(session_id)
        if not context:
            return {}

        return {
            "city": context.city or "",
            "start_date": context.start_date or "",
            "end_date": context.end_date or "",
            "travel_days": context.travel_days or 0,
            "transportation": context.transportation or "",
            "accommodation": context.accommodation or "",
            "preferences": json.loads(context.preferences) if context.preferences else [],
            "free_text": context.free_text or "",
            "status": context.status,
        }

    def set_plan(self, session_id: str, plan: Dict[str, Any]):
        """保存生成的旅行计划"""
        self.update_trip_context(
            session_id=session_id,
            plan_json=json.dumps(plan, ensure_ascii=False),
            status="completed"
        )
        self.update_session_status(session_id, "completed")

    def get_plan(self, session_id: str) -> Optional[Dict[str, Any]]:
        """获取已保存的旅行计划"""
        context = self.get_trip_context(session_id)
        if context and context.plan_json:
            return json.loads(context.plan_json)
        return None

    def clear_messages(self, session_id: str):
        """清空会话消息（保留上下文）"""
        self.db.query(Message).filter(Message.session_id == session_id).delete()
        self.db.commit()
