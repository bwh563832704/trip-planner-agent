"""POI图片API路由"""

from fastapi import APIRouter, HTTPException
from typing import Optional
from ...services.amap_service import get_amap_service
from ...services.image_service import get_image_service

router = APIRouter(prefix="/poi", tags=["POI"])


@router.get(
    "/photo",
    summary="获取景点图片",
    description="根据景点名称搜索图片，支持坐标约束（3km范围内），使用高德POI搜索获取真实景点图片"
)
async def get_attraction_photo(
    name: str,
    city: Optional[str] = None,
    longitude: Optional[float] = None,
    latitude: Optional[float] = None,
):
    """
    获取景点图片

    Args:
        name: 景点名称
        city: 城市名称（用于增强搜索）
        longitude: 景点经度（用于3km范围约束）
        latitude: 景点纬度（用于3km范围约束）

    Returns:
        图片URL列表
    """
    try:
        from ...models.schemas import Location

        image_service = get_image_service()
        amap_service = get_amap_service()

        # 构建坐标对象（如果提供了经纬度）
        location = None
        if longitude is not None and latitude is not None:
            location = Location(longitude=longitude, latitude=latitude)
            print(f"[图片API] 使用坐标约束: {name} @ ({longitude}, {latitude})")

        # 1. 使用高德图片服务搜索（基于POI搜索，支持坐标约束）
        photos = image_service.search_photos(name, city=city, count=5, location=location)

        # 2. 如果没有结果，退化到直接用高德POI搜索获取图片
        if not photos and city:
            try:
                # 如果有坐标，优先用周边搜索
                if location:
                    loc_str = f"{location.longitude},{location.latitude}"
                    pois = amap_service.around_search(
                        location=loc_str,
                        keywords=name,
                        radius=3000,
                        city=city,
                        citylimit=True,
                        page_size=25,
                    )
                else:
                    pois = amap_service.search_poi(name, city, citylimit=True)

                if pois and len(pois) > 0:
                    # 过滤非景区类型
                    for poi in pois:
                        if amap_service.is_excluded_type(poi.type):
                            continue
                        if poi.photos:
                            for photo_url in poi.photos[:5]:
                                photos.append({
                                    "url": photo_url,
                                    "thumbnail": photo_url,
                                    "title": poi.name,
                                })
                            break
            except Exception as e:
                print(f"[WARN] 高德POI图片获取失败: {e}")

        # 3. 如果还是没有，尝试更宽泛的关键词搜索
        if not photos and city:
            photos = image_service.search_photos(f"{name} 风景", city=city, count=3, location=location)

        # 提取第一张图片的URL作为快捷访问
        photo_url = None
        if photos and len(photos) > 0:
            photo_url = photos[0].get("url", "")

        return {
            "success": True,
            "message": f"获取到 {len(photos)} 张图片",
            "data": {
                "name": name,
                "photo_url": photo_url,
                "photos": photos
            }
        }

    except Exception as e:
        print(f"❌ 获取景点图片失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"获取景点图片失败: {str(e)}"
        )
