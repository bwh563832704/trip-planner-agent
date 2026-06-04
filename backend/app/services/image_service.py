"""图片搜索服务 - 基于高德地图 POI 搜索

使用高德地图 POI 搜索 API 获取景点/餐厅/酒店的图片。
复用高德地图 API Key，无需额外配置。
"""

from typing import List, Optional
from .amap_service import get_amap_service
from ..models.schemas import POIInfo, Location


class ImageService:
    """图片搜索服务（基于高德 POI）"""

    # 搜索半径（米）
    SEARCH_RADIUS = 3000

    # 排除的 POI 名称关键词（避免同名餐饮店、小卖部等）
    EXCLUDED_NAME_PATTERNS = [
        "便利店", "超市", "小卖部", "杂货店", "商店", "商铺",
        "餐厅", "饭店", "餐馆", "酒楼", "酒店", "宾馆", "旅馆",
        "面馆", "饺子馆", "烧烤", "火锅", "快餐", "小吃",
        "咖啡", "奶茶", "饮品", "奶茶店", "咖啡厅",
        "药店", "药房", "诊所", "医院",
        "银行", "ATM", "加油站", "停车场",
        "公交站", "地铁站", "火车站", "汽车站",
        "营业厅", "服务中心", "管理处",
    ]

    # 图片标题中排除的关键词（带文字的宣传图常见词）
    EXCLUDED_PHOTO_TITLE_PATTERNS = [
        "菜单", "价目表", "价格表", "收费标准", "门票价格",
        "营业时间", "联系方式", "电话", "地址",
        "招聘", "诚聘", "招工", "加盟",
        "欢迎", "特惠", "促销", "打折", "优惠",
        "招牌", "门头", "门面", "外观",
        "导览图", "路线图", "示意图", "平面图",
    ]

    def __init__(self):
        self.amap_service = get_amap_service()
        print("[OK] 图片服务初始化成功（基于高德 POI）")

    def _is_excluded_poi(self, poi: POIInfo) -> bool:
        """判断 POI 是否为需要排除的非景区类型

        Args:
            poi: POI 信息

        Returns:
            是否需要排除
        """
        # 1. 类型检查：排除餐饮、购物、生活服务等
        if self.amap_service.is_excluded_type(poi.type):
            return True

        # 2. 名称检查：排除明显的商业设施
        name_lower = poi.name.lower() if poi.name else ""
        for pattern in self.EXCLUDED_NAME_PATTERNS:
            if pattern in name_lower:
                return True

        return False

    def _has_text_in_photo(self, photo_url: str, title: str = "") -> bool:
        """启发式判断图片是否可能包含大量文字

        基于 URL 特征和标题关键词进行判断。

        Args:
            photo_url: 图片 URL
            title: 图片标题

        Returns:
            是否可能包含大量文字
        """
        if title:
            title_lower = title.lower()
            for pattern in self.EXCLUDED_PHOTO_TITLE_PATTERNS:
                if pattern in title_lower:
                    return True

        # URL 中包含某些模式也可能是文字图
        url_lower = photo_url.lower() if photo_url else ""
        text_indicators = ["menu", "price", "ticket", "sign", "board"]
        for indicator in text_indicators:
            if indicator in url_lower:
                return True

        return False

    def _score_poi_match(self, poi: POIInfo, target_name: str) -> int:
        """计算 POI 与目标景点名称的匹配度分数

        分数越高表示越匹配。

        Args:
            poi: POI 信息
            target_name: 目标景点名称

        Returns:
            匹配分数
        """
        score = 0
        poi_name = poi.name or ""
        target_lower = target_name.lower()
        poi_lower = poi_name.lower()

        # 完全匹配最高优先级
        if poi_name == target_name:
            score += 100
        # 包含关系
        elif target_lower in poi_lower or poi_lower in target_lower:
            score += 80

        # 风景名胜类型加分
        if self.amap_service.is_scenic_type(poi.type):
            score += 50

        # 有图片加分
        if poi.photos:
            score += 20

        return score

    def search_photos(
        self,
        query: str,
        city: Optional[str] = None,
        count: int = 5,
        location: Optional[Location] = None,
    ) -> List[dict]:
        """搜索图片

        优先使用坐标+半径的周边搜索，确保 POI 在目标景区附近。
        如果没有坐标，则退化为关键词搜索。

        Args:
            query: 搜索关键词（景点/景区名称）
            city: 城市名称，用于提高搜索精度
            count: 返回数量上限
            location: 目标景区坐标，用于 3km 范围约束

        Returns:
            图片列表，每项包含 url, thumbnail, title, source_name
        """
        search_city = city or (query.split()[0] if " " in query else query)
        results = []

        try:
            # ========== 策略 1: 有坐标时使用周边搜索（最精确）==========
            if location and location.longitude and location.latitude:
                loc_str = f"{location.longitude},{location.latitude}"

                # 混合查询：景区名称 + 风景名胜类型
                # 同时搜索关键词匹配和风景名胜类型的 POI
                print(f"[图片搜索] 使用周边搜索: {query} @ {loc_str} 半径{self.SEARCH_RADIUS}m")

                # 1a. 周边搜索：关键词 + 3km范围
                pois_by_keyword = self.amap_service.around_search(
                    location=loc_str,
                    keywords=query,
                    radius=self.SEARCH_RADIUS,
                    city=search_city,
                    citylimit=True,
                    page_size=25,
                )

                # 1b. 周边搜索：风景名胜类型 + 3km范围（不限制关键词，扩大覆盖面）
                pois_by_type = self.amap_service.around_search(
                    location=loc_str,
                    keywords=query,  # 仍带关键词过滤，但放宽
                    types="110000|110100|110200",  # 风景名胜 | 公园广场 | 旅游景点
                    radius=self.SEARCH_RADIUS,
                    city=search_city,
                    citylimit=True,
                    page_size=25,
                )

                # 合并结果，去重
                all_pois = {}
                for poi in pois_by_keyword + pois_by_type:
                    if poi.id and poi.id not in all_pois:
                        all_pois[poi.id] = poi

                # 过滤和排序
                scored_pois = []
                for poi in all_pois.values():
                    # 排除非景区类型
                    if self._is_excluded_poi(poi):
                        continue
                    score = self._score_poi_match(poi, query)
                    scored_pois.append((score, poi))

                # 按匹配度排序
                scored_pois.sort(key=lambda x: x[0], reverse=True)

                for score, poi in scored_pois:
                    if poi.photos:
                        for photo_url in poi.photos:
                            if self._has_text_in_photo(photo_url, poi.name):
                                continue
                            if photo_url and photo_url not in [r["url"] for r in results]:
                                results.append({
                                    "url": photo_url,
                                    "thumbnail": photo_url,
                                    "title": poi.name,
                                    "source_name": poi.name,
                                    "score": score,
                                })
                            if len(results) >= count:
                                break
                    if len(results) >= count:
                        break

                if results:
                    print(f"[图片搜索] 周边搜索成功，获取 {len(results)} 张图片")
                    return results

            # ========== 策略 2: 退化到关键词搜索（无坐标或周边搜索无结果）==========
            print(f"[图片搜索] 退化为关键词搜索: {query} in {search_city}")

            # 先用精确关键词搜索
            pois = self.amap_service.search_poi(query, search_city, citylimit=True)

            # 过滤和排序
            scored_pois = []
            for poi in pois:
                if self._is_excluded_poi(poi):
                    continue
                score = self._score_poi_match(poi, query)
                scored_pois.append((score, poi))

            scored_pois.sort(key=lambda x: x[0], reverse=True)

            for score, poi in scored_pois:
                if poi.photos:
                    for photo_url in poi.photos:
                        if self._has_text_in_photo(photo_url, poi.name):
                            continue
                        if photo_url and photo_url not in [r["url"] for r in results]:
                            results.append({
                                "url": photo_url,
                                "thumbnail": photo_url,
                                "title": poi.name,
                                "source_name": poi.name,
                                "score": score,
                            })
                        if len(results) >= count:
                            break
                if len(results) >= count:
                    break

            return results

        except Exception as e:
            print(f"[WARN] 高德图片搜索失败: {str(e)}")
            return []


# 全局实例
_image_service = None


def get_image_service() -> ImageService:
    """获取图片服务实例（单例）"""
    global _image_service
    if _image_service is None:
        _image_service = ImageService()
    return _image_service
