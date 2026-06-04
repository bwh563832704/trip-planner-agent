"""请求 ID 中间件

为每个请求生成唯一 ID，便于日志追踪和问题排查。
"""

import uuid
from typing import Optional

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response


class RequestIDMiddleware(BaseHTTPMiddleware):
    """请求 ID 中间件

    为每个请求生成唯一 ID，并添加到响应头中。
    如果请求中已包含 X-Request-ID，则使用传入的 ID。
    """

    def __init__(self, app, header_name: str = "X-Request-ID"):
        super().__init__(app)
        self.header_name = header_name

    async def dispatch(self, request: Request, call_next) -> Response:
        # 优先使用请求中传入的 Request-ID
        request_id = request.headers.get(self.header_name)
        if not request_id:
            request_id = str(uuid.uuid4())

        # 将 request_id 附加到请求状态，供后续使用
        request.state.request_id = request_id

        # 继续处理请求
        response = await call_next(request)

        # 在响应头中返回 request_id
        response.headers[self.header_name] = request_id

        return response


def get_request_id(request: Request) -> Optional[str]:
    """从请求中获取 request_id"""
    return getattr(request.state, "request_id", None)
