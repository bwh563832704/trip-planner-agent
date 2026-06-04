"""高德地图服务封装 - 直接调用HTTP API (v5 POI搜索 + v3 其他服务)

同时提供 LangChain StructuredTool，供 ReAct Agent 调用。
"""

import requests
import json
from typing import List, Dict, Any, Optional
from ..config import get_settings
from ..models.schemas import Location, POIInfo, WeatherInfo


class AmapService:
    """高德地图服务封装类"""

    def __init__(self):
        """初始化服务"""
        settings = get_settings()
        self.api_key = settings.amap_api_key
        self.base_url_v3 = "https://restapi.amap.com/v3"
        self.base_url_v5 = "https://restapi.amap.com/v5"

    def _request(self, endpoint: str, params: dict, version: str = "v3") -> dict:
        """发送HTTP请求"""
        params["key"] = self.api_key
        params["output"] = "JSON"
        base_url = self.base_url_v3 if version == "v3" else self.base_url_v5
        url = f"{base_url}/{endpoint}"
        try:
            resp = requests.get(url, params=params, timeout=15)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            print(f"高德API请求失败 {endpoint}: {str(e)}")
            return {}

    def _parse_photos(self, poi_photos) -> List[str]:
        """解析POI图片数据（兼容v3和v5格式）

        v3格式: [{"url": "..."}, ...] 或 [{"url": "...", "title": "..."}, ...]
        v5格式: {"title": "...", "url": "..."} 或 [{"title": "...", "url": "..."}, ...]
        """
        photos = []
        if not poi_photos:
            return photos

        # v5格式: 单个对象
        if isinstance(poi_photos, dict):
            url = poi_photos.get("url", "")
            if url:
                photos.append(url)
        # v3/v5格式: 列表
        elif isinstance(poi_photos, list):
            for photo in poi_photos:
                if isinstance(photo, dict):
                    url = photo.get("url", "")
                    if url:
                        photos.append(url)

        return photos

    def _poi_to_info(self, p: dict) -> POIInfo:
        """将POI原始数据转换为POIInfo对象（兼容v3和v5）"""
        loc_parts = p.get("location", "0,0").split(",")
        try:
            lng = float(loc_parts[0]) if len(loc_parts) > 0 else 0
            lat = float(loc_parts[1]) if len(loc_parts) > 1 else 0
        except ValueError:
            lng, lat = 0, 0

        # 解析图片（兼容v3和v5）
        photos = self._parse_photos(p.get("photos"))

        # 解析评分（v3: biz_ext.rating, v5: rating）
        rating = ""
        if p.get("rating"):
            rating = str(p.get("rating"))
        elif p.get("biz_ext") and p["biz_ext"].get("rating"):
            rating = str(p["biz_ext"]["rating"])

        # 解析电话（v3: tel, v5: tel）
        tel = p.get("tel", "")
        if not isinstance(tel, str):
            tel = ""

        return POIInfo(
            id=p.get("id", ""),
            name=p.get("name", ""),
            address=p.get("address", ""),
            location=Location(longitude=lng, latitude=lat),
            type=p.get("type", ""),
            tel=tel,
            rating=rating,
            photos=photos
        )

    def search_poi(self, keywords: str, city: str, citylimit: bool = True) -> List[POIInfo]:
        """关键字搜索POI (v5 API)

        Args:
            keywords: 搜索关键词
            city: 城市名称（v5中使用region参数）
            citylimit: 是否限制在城市范围内

        Returns:
            POI列表
        """
        data = self._request("place/text", {
            "keywords": keywords,
            "region": city,
            "city_limit": "true" if citylimit else "false",
            "show_fields": "photos,business",
            "page_size": 25,
            "page_num": 1,
        }, version="v5")

        pois = []
        for p in data.get("pois", []):
            try:
                pois.append(self._poi_to_info(p))
            except Exception as e:
                print(f"[WARN] 解析POI失败: {e}")
                continue
        return pois

    # ========== POI 类型过滤常量 ==========
    # 风景名胜类（优先保留）
    SCENIC_TYPE_PREFIXES = ("11",)  # 110000=风景名胜, 110100=公园广场, 110200=旅游景点...
    # 需要排除的非景区类型前缀
    EXCLUDED_TYPE_PREFIXES = (
        "05",   # 餐饮
        "06",   # 购物
        "07",   # 生活服务
        "08",   # 体育休闲
        "09",   # 医疗保健
        "10",   # 住宿
        "13",   # 汽车服务
        "14",   # 汽车销售
        "15",   # 交通设施
        "16",   # 金融保险
        "17",   # 公司企业
        "20",   # 道路附属
    )

    def around_search(
        self,
        location: str,
        keywords: Optional[str] = None,
        types: Optional[str] = None,
        radius: int = 5000,
        city: Optional[str] = None,
        citylimit: bool = True,
        page_size: int = 25,
        page_num: int = 1,
    ) -> List[POIInfo]:
        """周边搜索POI (v5 API)

        以指定坐标为中心，搜索周边的兴趣点。

        Args:
            location: 中心点坐标，格式"经度,纬度"，如"116.473168,39.993015"
            keywords: 搜索关键词（可选）
            types: 指定地点类型，多个用"|"分隔（可选）
            radius: 搜索半径（米），范围0-50000，默认5000
            city: 城市名称，用于city_limit限制（可选）
            citylimit: 是否限制在城市范围内
            page_size: 每页条数，1-25，默认25
            page_num: 页码，默认1

        Returns:
            POI列表
        """
        params = {
            "location": location,
            "radius": min(radius, 50000),
            "show_fields": "photos,business",
            "page_size": min(max(page_size, 1), 25),
            "page_num": max(page_num, 1),
        }

        if keywords:
            params["keywords"] = keywords
        if types:
            params["types"] = types
        if city:
            params["region"] = city
            params["city_limit"] = "true" if citylimit else "false"

        data = self._request("place/around", params, version="v5")

        pois = []
        for p in data.get("pois", []):
            try:
                pois.append(self._poi_to_info(p))
            except Exception as e:
                print(f"[WARN] 解析POI失败: {e}")
                continue
        return pois

    def is_scenic_type(self, typecode: str) -> bool:
        """判断POI类型是否为风景名胜类

        Args:
            typecode: 高德POI类型编码

        Returns:
            是否为风景名胜类
        """
        if not typecode:
            return False
        return typecode.startswith(self.SCENIC_TYPE_PREFIXES)

    def is_excluded_type(self, typecode: str) -> bool:
        """判断POI类型是否为需要排除的非景区类型

        Args:
            typecode: 高德POI类型编码

        Returns:
            是否需要排除
        """
        if not typecode:
            return False
        return typecode.startswith(self.EXCLUDED_TYPE_PREFIXES)

    def get_weather(self, city: str) -> List[WeatherInfo]:
        """查询天气 (v3 API)"""
        data = self._request("weather/weatherInfo", {
            "city": city,
            "extensions": "all",
        }, version="v3")

        weather_list = []
        forecasts = data.get("forecasts", [])
        for f in forecasts:
            for cast in f.get("casts", []):
                try:
                    day_temp = int(cast.get("daytemp", 0)) if cast.get("daytemp") is not None else 0
                    night_temp = int(cast.get("nighttemp", 0)) if cast.get("nighttemp") is not None else 0
                except ValueError:
                    day_temp, night_temp = 0, 0

                weather_list.append(WeatherInfo(
                    date=cast.get("date", ""),
                    day_weather=cast.get("dayweather", ""),
                    night_weather=cast.get("nightweather", ""),
                    day_temp=day_temp,
                    night_temp=night_temp,
                    wind_direction=cast.get("daywind", ""),
                    wind_power=cast.get("daypower", "")
                ))
        return weather_list

    def plan_route(
        self,
        origin_address: str,
        destination_address: str,
        origin_city: Optional[str] = None,
        destination_city: Optional[str] = None,
        route_type: str = "walking"
    ) -> Dict[str, Any]:
        """规划路线 (v3 API)"""
        origin_loc = self.geocode(origin_address, origin_city)
        dest_loc = self.geocode(destination_address, destination_city)
        if not origin_loc or not dest_loc:
            return {"error": "无法获取起点或终点坐标"}

        type_map = {
            "walking": "walking",
            "driving": "driving",
            "transit": "transit/integrated"
        }
        path_type = type_map.get(route_type, "walking")

        params = {
            "origin": f"{origin_loc.longitude},{origin_loc.latitude}",
            "destination": f"{dest_loc.longitude},{dest_loc.latitude}",
        }
        if route_type == "transit":
            params["city"] = origin_city or ""
            params["cityd"] = destination_city or ""

        return self._request(f"direction/{path_type}", params, version="v3")

    def geocode(self, address: str, city: Optional[str] = None) -> Optional[Location]:
        """地理编码 (v3 API)"""
        params = {"address": address}
        if city:
            params["city"] = city

        data = self._request("geocode/geo", params, version="v3")
        geocodes = data.get("geocodes", [])
        if geocodes:
            loc = geocodes[0].get("location", "0,0").split(",")
            try:
                return Location(longitude=float(loc[0]), latitude=float(loc[1]))
            except ValueError:
                return None
        return None

# 创建全局服务实例
_amap_service = None


def get_amap_service() -> AmapService:
    """获取高德地图服务实例(单例模式)"""
    global _amap_service

    if _amap_service is None:
        _amap_service = AmapService()

    return _amap_service


# ========== LangChain 工具封装（供 ReAct Agent 使用）==========

def _search_poi_impl(keywords: str, city: str) -> str:
    """搜索POI的底层实现（纯同步，供 Agent 调用）"""
    service = get_amap_service()
    results = service.search_poi(keywords, city)
    if not results:
        return f"未在 {city} 找到 '{keywords}' 相关结果"

    items = []
    for r in results[:8]:
        items.append({
            "name": r.name,
            "address": r.address,
            "location": {"longitude": r.location.longitude, "latitude": r.location.latitude},
            "type": r.type,
            "rating": r.rating,
        })
    return json.dumps(items, ensure_ascii=False)


def _get_weather_impl(city: str) -> str:
    """查询天气的底层实现（纯同步，供 Agent 调用）"""
    service = get_amap_service()
    results = service.get_weather(city)
    if not results:
        return f"未找到 {city} 的天气信息"

    items = []
    for w in results[:7]:
        items.append({
            "date": w.date,
            "day_weather": w.day_weather,
            "night_weather": w.night_weather,
            "day_temp": w.day_temp,
            "night_temp": w.night_temp,
            "wind_direction": w.wind_direction,
            "wind_power": w.wind_power,
        })
    return json.dumps(items, ensure_ascii=False)

