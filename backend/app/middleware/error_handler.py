"""全局错误处理

统一处理 API 异常，返回标准化的错误响应格式。
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from ..models.schemas import ErrorResponse


def setup_error_handlers(app: FastAPI) -> None:
    """注册全局错误处理器"""

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ):
        """处理请求参数验证错误 (422)"""
        errors = []
        for error in exc.errors():
            loc = " -> ".join(str(x) for x in error.get("loc", []))
            msg = error.get("msg", "")
            errors.append(f"{loc}: {msg}")

        return JSONResponse(
            status_code=422,
            content=ErrorResponse(
                success=False,
                message="请求参数验证失败",
                error_code="VALIDATION_ERROR",
                detail=errors,
            ).model_dump(),
        )

    @app.exception_handler(ValidationError)
    async def pydantic_validation_handler(request: Request, exc: ValidationError):
        """处理 Pydantic 模型验证错误"""
        errors = []
        for error in exc.errors():
            loc = " -> ".join(str(x) for x in error.get("loc", []))
            msg = error.get("msg", "")
            errors.append(f"{loc}: {msg}")

        return JSONResponse(
            status_code=422,
            content=ErrorResponse(
                success=False,
                message="数据验证失败",
                error_code="DATA_VALIDATION_ERROR",
                detail=errors,
            ).model_dump(),
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        """处理未捕获的通用异常 (500)"""
        import traceback

        error_msg = str(exc) if str(exc) else "未知错误"
        traceback_str = traceback.format_exc()

        # 打印详细错误信息到服务端日志
        print(f"[错误] 未捕获的异常: {error_msg}")
        print(traceback_str)

        return JSONResponse(
            status_code=500,
            content=ErrorResponse(
                success=False,
                message="服务器内部错误",
                error_code="INTERNAL_ERROR",
                detail=[error_msg],
            ).model_dump(),
        )
