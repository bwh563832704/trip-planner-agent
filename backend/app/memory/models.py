"""SQLAlchemy 数据模型"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship

from .database import Base


class Session(Base):
    """会话表 - 每个用户对话对应一个会话"""
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(64), unique=True, index=True, nullable=False)
    status = Column(String(20), default="active")  # active, planning, completed, closed
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关联
    messages = relationship("Message", back_populates="session", cascade="all, delete-orphan")
    trip_context = relationship("TripContext", back_populates="session", uselist=False, cascade="all, delete-orphan")


class Message(Base):
    """消息表 - 存储对话历史"""
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(64), ForeignKey("sessions.session_id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String(20), nullable=False)  # user, assistant, system, tool
    content = Column(Text, nullable=False)
    message_type = Column(String(20), default="chat")  # chat, info, plan, error, question
    created_at = Column(DateTime, default=datetime.utcnow)

    # 关联
    session = relationship("Session", back_populates="messages")


class TripContext(Base):
    """旅行上下文表 - 存储从对话中提取的旅行信息"""
    __tablename__ = "trip_contexts"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(64), ForeignKey("sessions.session_id", ondelete="CASCADE"), unique=True, nullable=False)

    # 旅行基本信息
    city = Column(String(100), default="")
    start_date = Column(String(20), default="")
    end_date = Column(String(20), default="")
    travel_days = Column(Integer, default=0)
    transportation = Column(String(50), default="")
    accommodation = Column(String(50), default="")
    preferences = Column(Text, default="[]")  # JSON 字符串列表
    free_text = Column(Text, default="")

    # 状态
    status = Column(String(20), default="collecting")  # collecting, ready, planning, completed

    # 生成的计划（JSON 字符串）
    plan_json = Column(Text, default="")

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关联
    session = relationship("Session", back_populates="trip_context")
