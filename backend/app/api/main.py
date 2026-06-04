"""FastAPI 主应用"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ..config import get_settings, validate_config, print_config
from ..middleware import RequestIDMiddleware, setup_error_handlers
from .routes import trip, poi, map as map_routes, chat

# 获取配置
settings = get_settings()

# 创建 FastAPI 应用
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="基于 LangGraph + LangChain 的智能旅行规划助手 API",
    docs_url="/docs",
    redoc_url="/redoc"
)

# 注册全局错误处理器
setup_error_handlers(app)

# 注册请求 ID 中间件
app.add_middleware(RequestIDMiddleware)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.get_cors_origins_list(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(trip.router, prefix="/api")
app.include_router(poi.router, prefix="/api")
app.include_router(map_routes.router, prefix="/api")
app.include_router(chat.router, prefix="/api")


@app.on_event("startup")
async def startup_event():
    """应用启动事件"""
    # Windows 编码修复
    import sys, io, os
    if sys.platform == "win32":
        os.environ["PYTHONIOENCODING"] = "utf-8"
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
            sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")
        except Exception:
            pass

    print("\n" + "="*60)
    print(f"[启动] {settings.app_name} v{settings.app_version}")
    print("="*60)

    # 打印配置信息
    print_config()

    # 验证配置
    try:
        validate_config()
        print("\n[OK] 配置验证通过")
    except ValueError as e:
        print(f"\n[错误] 配置验证失败:\n{e}")
        print("\n请检查 .env 文件并确保所有必要的配置项都已设置")
        raise

    # 初始化数据库
    print("\n[步骤1] 初始化数据库...")
    from ..memory.database import init_db
    init_db()
    print("[OK] 数据库初始化完成")

    print("\n" + "="*60)
    print("[架构] LangGraph + LangChain 多智能体系统 + 记忆系统")
    print("[特性] 对话式交互 | 记忆持久化 | 请求追踪")
    print("[API] 对话接口: POST /api/chat")
    print("[API] 生成计划: POST /api/chat/plan")
    print("[文档] API 文档: http://localhost:8000/docs")
    print("[文档] ReDoc 文档: http://localhost:8000/redoc")
    print("="*60 + "\n")


@app.on_event("shutdown")
async def shutdown_event():
    """应用关闭事件"""
    print("\n" + "="*60)
    print("[关闭] 应用正在关闭...")
    print("="*60 + "\n")


@app.get("/")
async def root():
    """根路径"""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "architecture": "LangGraph + LangChain",
        "features": ["request_tracing", "parallel_agents", "unified_errors"],
        "docs": "/docs",
        "redoc": "/redoc"
    }


@app.get("/health")
async def health():
    """健康检查"""
    return {
        "status": "healthy",
        "service": settings.app_name,
        "version": settings.app_version,
        "architecture": "LangGraph + MCP"
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.api.main:app",
        host=settings.host,
        port=settings.port,
        reload=True
    )
