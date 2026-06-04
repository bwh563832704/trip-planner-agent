"""API路由模块"""

from .trip import router as trip_router
from .poi import router as poi_router
from .map import router as map_router
from .chat import router as chat_router

__all__ = ["trip_router", "poi_router", "map_router", "chat_router"]

