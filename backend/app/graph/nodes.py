"""LangGraph 节点定义 - 数据收集节点直接调用 API，仅 planner 使用 LLM"""

import json
from datetime import datetime, timedelta

from langchain_core.messages import SystemMessage, HumanMessage

from ..services.llm_service import get_llm
from ..models.schemas import TripRequest, TripPlan, DayPlan, Attraction, Meal, Location, Hotel
from .state import TripPlanningState
from ..services.amap_service import (
    get_amap_service,
    _search_poi_impl,
    _get_weather_impl,
)
from ..services.rag_service import search_travel_guides

# ========== 延迟初始化的缓存 ==========
_llm_instance = None


def _get_llm():
    """获取 LLM 实例 (延迟初始化)"""
    global _llm_instance
    if _llm_instance is None:
        _llm_instance = get_llm()
    return _llm_instance


# ========== 节点提示词 ==========

PLANNER_AGENT_PROMPT = """你是行程规划专家。你的任务是根据景点信息和天气信息，生成详细的旅行计划。

请严格按照以下 JSON 格式返回旅行计划:
```json
{
  "city": "城市名称",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "days": [
    {
      "date": "YYYY-MM-DD",
      "day_index": 0,
      "description": "第1天行程概述",
      "transportation": "交通方式",
      "accommodation": "住宿类型",
      "hotel": {
        "name": "酒店名称",
        "address": "酒店地址",
        "location": {"longitude": 0.0, "latitude": 0.0},
        "price_range": "300-500元",
        "rating": "4.5",
        "distance": "距离景点2公里",
        "type": "经济型酒店",
        "estimated_cost": 400
      },
      "attractions": [
        {
          "name": "景点名称",
          "address": "详细地址",
          "location": {"longitude": 0.0, "latitude": 0.0},
          "visit_duration": 120,
          "description": "景点详细描述",
          "category": "景点类别",
          "ticket_price": 60
        }
      ],
      "meals": [
        {"type": "breakfast", "name": "早餐推荐", "description": "早餐描述", "estimated_cost": 30},
        {"type": "lunch", "name": "午餐推荐", "description": "午餐描述", "estimated_cost": 50},
        {"type": "dinner", "name": "晚餐推荐", "description": "晚餐描述", "estimated_cost": 80}
      ]
    }
  ],
  "weather_info": [
    {
      "date": "YYYY-MM-DD",
      "day_weather": "晴",
      "night_weather": "多云",
      "day_temp": 25,
      "night_temp": 15,
      "wind_direction": "南风",
      "wind_power": "1-3级"
    }
  ],
  "overall_suggestions": "总体建议",
  "budget": {
    "total_attractions": 180,
    "total_hotels": 1200,
    "total_meals": 480,
    "total_transportation": 200,
    "total": 2060
  }
}
```

**重要提示:**
1. weather_info 数组必须包含每一天的天气信息
2. 温度必须是纯数字 (不要带 °C 等单位)
3. 每天安排 2-3 个景点
4. 考虑景点之间的距离和游览时间
5. 每天必须包含早中晚三餐
6. 提供实用的旅行建议
7. **酒店安排规则**:
   - 每天的酒店必须从搜索结果中选择，使用真实的酒店名称和地址
   - 优先选择靠近当天景点的酒店，减少交通时间
   - 多天行程建议每天推荐不同的酒店，让用户体验不同区域的住宿
8. **餐饮推荐规则**:
   - 每餐推荐当地特色美食，不要泛泛地说"当地早餐"
   - 早餐可以简单些（如：豆浆油条、小笼包），午晚餐要有特色（如：北京烤鸭、川菜火锅）
   - 参考城市的美食特色来推荐具体的餐厅或菜品名称
9. **景点坐标规则**:
   - 必须使用景点搜索结果中的真实经纬度坐标
   - 不要编造坐标或使用示例中的占位坐标(0.0, 0.0)
10. **必须包含预算信息**:
   - 景点门票价格 (ticket_price)
   - 餐饮预估费用 (estimated_cost)
   - 酒店预估费用 (estimated_cost)
   - 预算汇总 (budget) 包含各项总费用
"""


# ========== 节点函数 ==========

async def attraction_node(state: TripPlanningState) -> dict:
    """景点搜索节点 - 直接调用高德 API"""
    try:
        request = state["request"]
        print(f"[步骤1] 景点搜索: 直接调用高德 API 搜索 {request.city} 的景点")

        # 根据用户偏好搜索景点，同时补充通用关键词
        keywords_list = []
        if request.preferences:
            keywords_list.extend(request.preferences[:2])  # 前两个偏好
        keywords_list.append("景点")
        keywords_list.append("景区")

        # 去重
        seen_kws = set()
        unique_kws = []
        for kw in keywords_list:
            kw = kw.strip()
            if kw and kw not in seen_kws:
                seen_kws.add(kw)
                unique_kws.append(kw)

        all_pois = []
        seen_names = set()
        for kw in unique_kws:
            result_json = _search_poi_impl(kw, request.city)
            try:
                pois = json.loads(result_json)
                if isinstance(pois, list):
                    for p in pois:
                        name = p.get("name", "")
                        if name and name not in seen_names:
                            seen_names.add(name)
                            all_pois.append(p)
            except Exception as e:
                print(f"  [警告] 解析失败 {kw}: {e}")

        # 限制最多 25 个
        all_pois = all_pois[:25]
        print(f"  共获取 {len(all_pois)} 个真实景点：{[p['name'] for p in all_pois[:5]]}...")

        return {"attractions": json.dumps(all_pois, ensure_ascii=False)}
    except Exception as e:
        print(f"[警告] 景点搜索失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return {"attractions": "", "errors": {"attraction": str(e)}}


async def weather_node(state: TripPlanningState) -> dict:
    """天气查询节点 - 直接调用高德 API"""
    try:
        request = state["request"]
        print(f"[步骤2] 天气查询: 直接调用高德 API 查询 {request.city} 的天气")

        result_json = _get_weather_impl(request.city)
        print(f"天气查询结果: {result_json[:200]}...")

        return {"weather": result_json}
    except Exception as e:
        print(f"[警告] 天气查询失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return {"weather": "", "errors": {"weather": str(e)}}


async def hotel_node(state: TripPlanningState) -> dict:
    """酒店推荐节点 - 直接调用高德 API（不通过 LLM 总结，保证数据真实）"""
    try:
        request = state["request"]
        print(f"[步骤3] 酒店搜索: 直接调用高德 API 搜索 {request.city} 的酒店")

        # 直接搜索多个关键词，合并去重
        accommodation = request.accommodation or "酒店"
        keywords_list = [accommodation, "酒店", "宾馆"]
        # 去除重复关键词
        seen_kws = set()
        unique_kws = []
        for kw in keywords_list:
            if kw not in seen_kws:
                seen_kws.add(kw)
                unique_kws.append(kw)

        all_pois = []
        seen_names = set()
        for kw in unique_kws:
            result_json = _search_poi_impl(kw, request.city)
            try:
                pois = json.loads(result_json)
                if isinstance(pois, list):
                    for p in pois:
                        name = p.get("name", "")
                        if name and name not in seen_names:
                            seen_names.add(name)
                            all_pois.append(p)
            except Exception as e:
                print(f"  [警告] 解析失败 {kw}: {e}")

        # 限制最多 15 个
        all_pois = all_pois[:15]
        print(f"  共获取 {len(all_pois)} 个真实酒店：{[p['name'] for p in all_pois[:5]]}...")

        # 输出 JSON 给 planner
        return {"hotels": json.dumps(all_pois, ensure_ascii=False)}
    except Exception as e:
        print(f"[警告] 酒店搜索失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return {"hotels": "", "errors": {"hotel": str(e)}}


async def restaurant_node(state: TripPlanningState) -> dict:
    """餐饮推荐节点 - 直接调用高德 API（保证餐厅真实存在）"""
    try:
        request = state["request"]
        print(f"[步骤4] 餐饮搜索: 直接调用高德 API 搜索 {request.city} 的餐厅")

        # 多关键词搜索，覆盖不同类型
        keywords_list = [
            "特色美食",
            "小吃",
            "餐厅",
            "网红餐厅",
            "早餐",
        ]

        all_pois = []
        seen_names = set()
        for kw in keywords_list:
            result_json = _search_poi_impl(kw, request.city)
            try:
                pois = json.loads(result_json)
                if isinstance(pois, list):
                    for p in pois:
                        name = p.get("name", "")
                        if name and name not in seen_names:
                            seen_names.add(name)
                            all_pois.append(p)
            except Exception as e:
                print(f"  [警告] 解析失败 {kw}: {e}")

        # 限制最多 25 个
        all_pois = all_pois[:25]
        print(f"  共获取 {len(all_pois)} 家真实餐厅：{[p['name'] for p in all_pois[:5]]}...")

        return {"restaurants": json.dumps(all_pois, ensure_ascii=False)}
    except Exception as e:
        print(f"[警告] 餐饮搜索失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return {"restaurants": "", "errors": {"restaurant": str(e)}}


async def planner_node(state: TripPlanningState) -> dict:
    """行程规划节点 (纯 LLM)"""
    try:
        request = state["request"]
        print("[步骤4] 行程规划 Agent 正在生成计划...")

        # 收集错误信息
        errors = state.get("errors", {})
        if errors:
            print(f"[提示] 前置节点有错误: {errors}")

        # 新增：RAG 检索旅游攻略
        print("[Planner] 检索旅游攻略...")
        travel_guides = search_travel_guides(
            city=request.city,
            query=" ".join(request.preferences) if request.preferences else "旅游攻略",
            top_k=3,
        )
        print(f"[Planner] 攻略检索完成，长度: {len(travel_guides)} 字符")

        # 构建规划查询
        query = _build_planner_query(
            request,
            state.get("attractions", ""),
            state.get("weather", ""),
            state.get("hotels", ""),
            state.get("restaurants", ""),
            travel_guides=travel_guides,
        )

        # 直接调用 LLM
        messages = [
            SystemMessage(content=PLANNER_AGENT_PROMPT),
            HumanMessage(content=query)
        ]
        result = await _get_llm().ainvoke(messages)

        response = result.content
        print(f"行程规划结果: {response[:300]}...")

        # 解析为 TripPlan
        trip_plan = _parse_response(response, request)

        # 校准景点坐标（LLM 生成的坐标可能不准确，用高德 POI 搜索重新定位）
        _calibrate_attraction_coordinates(trip_plan, request.city)

        # 强制使用真实 POI 数据（防止 LLM 编造酒店/餐厅）
        trip_plan = _enforce_real_pois(
            trip_plan,
            state.get("hotels", ""),
            state.get("restaurants", "")
        )

        return {"plan": trip_plan}
    except Exception as e:
        print(f"[警告] 行程规划失败: {str(e)}")
        import traceback
        traceback.print_exc()
        fallback = _create_fallback_plan(request)
        return {"plan": fallback, "errors": {"planner": str(e)}}


def _build_planner_query(
    request: TripRequest,
    attractions: str,
    weather: str,
    hotels: str = "",
    restaurants: str = "",
    travel_guides: str = "",
) -> str:
    """构建行程规划查询"""
    query = f"""请根据以下信息生成 {request.city} 的 {request.travel_days} 天旅行计划:

**基本信息:**
- 城市: {request.city}
- 日期: {request.start_date} 至 {request.end_date}
- 天数: {request.travel_days} 天
- 交通方式: {request.transportation}
- 住宿: {request.accommodation}
- 偏好: {', '.join(request.preferences) if request.preferences else '无'}

⚠️ **重要：以下景点、酒店、餐厅都是通过高德地图 API 实时搜索的真实数据，必须严格从这些数据中选择，绝对不能编造或修改名称！**

**真实景点数据（必须从中选择，使用搜索结果中的真实名称和坐标）:**
{attractions if attractions else '（暂无景点信息，请基于常识推荐）'}

**天气信息:**
{weather if weather else '（暂无天气信息，请基于常识推荐）'}

**真实酒店数据（必须从中选择真实存在的酒店）:**
{hotels if hotels else '（暂无酒店信息，请基于常识推荐）'}

**真实餐厅数据（必须从中选择真实存在的餐厅作为 meals.name）:**
{restaurants if restaurants else '（暂无餐厅信息，请基于常识推荐）'}
"""

    # 加入旅游攻略参考
    if travel_guides and "未找到" not in travel_guides and "不可用" not in travel_guides:
        query += f"\n{travel_guides}\n"

    query += """
**严格要求:**
1. 每天安排 2-3 个景点，景点 name/address/location 必须来自上面的"真实景点数据"
2. 每天必须包含早中晚三餐：
   - meals[].name 必须是上面"真实餐厅数据"中的真实餐厅名（如：胡大饭馆、海底捞、聚宝源等）
   - meals[].address 也要从真实数据中取
   - **绝对不要编造餐厅名**，比如不能写"老北京炸酱面"、"某某小吃店"
3. 每天推荐一个真实存在的酒店（hotel.name 来自上面"真实酒店数据"）
4. 多天行程建议每天换不同的酒店
5. 酒店、餐厅与当天景点之间的距离尽可能短
6. 返回完整的 JSON 格式数据
7. 景点/酒店/餐厅的经纬度坐标都要使用真实搜索数据中的坐标
8. **参考攻略信息**：如果上方提供了"旅游攻略参考信息"，请优先参考其中的景点推荐、美食推荐、特色体验等内容，让行程更有当地特色和实用价值
9.相邻天数的景点距离之和相加尽可能短。比如：三天的旅行规划有三个景点呈直线，那就按顺序游览，让总路程尽可能短，不走回头路
"""
    if request.free_text_input:
        query += f"\n**额外要求:** {request.free_text_input}"

    return query


def _calibrate_attraction_coordinates(plan: TripPlan, city: str) -> None:
    """校准景点坐标

    LLM 生成的坐标可能不准确（编造或理解偏差），用高德 POI 搜索重新定位。
    每个景点只搜索一次，取第一个最匹配结果的坐标。
    """
    if not city or not plan.days:
        return

    amap_service = get_amap_service()
    for day in plan.days:
        for attraction in day.attractions:
            if not attraction.name:
                continue
            try:
                pois = amap_service.search_poi(attraction.name, city, citylimit=True)
                if not pois:
                    continue

                # 取名称最匹配的 POI
                matched = None
                for p in pois:
                    if p.name == attraction.name or attraction.name in p.name or p.name in attraction.name:
                        matched = p
                        break
                if not matched:
                    matched = pois[0]

                if matched.location:
                    old = f"({getattr(attraction.location, 'longitude', 0):.4f}, {getattr(attraction.location, 'latitude', 0):.4f})"
                    new = f"({matched.location.longitude:.4f}, {matched.location.latitude:.4f})"
                    if old != new:
                        print(f"[坐标校准] {attraction.name}: {old} -> {new}")
                        attraction.location = matched.location
                        if matched.address and (not attraction.address or attraction.address == f"{city}市"):
                            attraction.address = matched.address
            except Exception as e:
                print(f"[WARN] 坐标校准跳过 {attraction.name}: {e}")


def _enforce_real_pois(plan: TripPlan, hotels_json: str, restaurants_json: str) -> TripPlan:
    """强制使用真实 POI 数据替换 LLM 可能编造的酒店/餐厅名

    遍历 plan 的每一天，将 hotel 和 meals 的 name/address/location 替换为真实搜索结果中的对应数据。
    """
    # 解析真实 POI 列表
    try:
        real_hotels = json.loads(hotels_json) if hotels_json else []
        if not isinstance(real_hotels, list):
            real_hotels = []
    except Exception:
        real_hotels = []

    try:
        real_restaurants = json.loads(restaurants_json) if restaurants_json else []
        if not isinstance(real_restaurants, list):
            real_restaurants = []
    except Exception:
        real_restaurants = []

    if not real_hotels and not real_restaurants:
        print("[POI校验] 无真实 POI 数据，跳过校验")
        return plan

    def find_match(target_name: str, candidates: list) -> dict:
        """从 candidates 中找最匹配 target_name 的 POI"""
        if not target_name or not candidates:
            return None
        # 1. 完全匹配
        for c in candidates:
            if c.get("name", "") == target_name:
                return c
        # 2. 子串双向匹配
        for c in candidates:
            cn = c.get("name", "")
            if cn and (cn in target_name or target_name in cn):
                return c
        # 3. 去括号后匹配（如 "全聚德(王府井店)" vs "全聚德"）
        target_base = target_name.split("(")[0].split("（")[0].strip()
        for c in candidates:
            cn_base = c.get("name", "").split("(")[0].split("（")[0].strip()
            if cn_base and target_base and (cn_base in target_base or target_base in cn_base):
                return c
        return None

    # 防止多天/多餐重复用同一家：round-robin 索引
    hotel_idx = 0
    restaurant_idx = 0
    # 本次规划中已使用的餐厅名（避免同一天的早午晚重复）
    used_restaurants_per_day = []

    for day_index, day in enumerate(plan.days):
        # 替换/补充酒店
        if real_hotels:
            current_hotel = day.hotel
            current_name = current_hotel.name if current_hotel else ""

            match = find_match(current_name, real_hotels) if current_name else None
            if not match:
                # 用 round-robin 选一个真实酒店
                match = real_hotels[hotel_idx % len(real_hotels)]
                hotel_idx += 1
                if current_name:
                    print(f"[POI校验] 酒店 '{current_name}' 不在真实列表，替换为 '{match['name']}'")
                else:
                    print(f"[POI校验] 第 {day_index+1} 天缺酒店，补充真实数据 '{match['name']}'")

            # 构造或更新 Hotel 对象
            from ..models.schemas import Hotel
            new_hotel = Hotel(
                name=match.get("name", ""),
                address=match.get("address", ""),
                location=Location(
                    longitude=match["location"]["longitude"],
                    latitude=match["location"]["latitude"]
                ) if match.get("location") else None,
                price_range=current_hotel.price_range if current_hotel else "",
                rating=current_hotel.rating if current_hotel else "",
                distance=current_hotel.distance if current_hotel else "",
                type=current_hotel.type if current_hotel else "",
                estimated_cost=current_hotel.estimated_cost if current_hotel else 0,
            )
            day.hotel = new_hotel

        # 替换/补充餐饮
        if day.meals and real_restaurants:
            used_today = set()
            for meal in day.meals:
                match = find_match(meal.name, real_restaurants)
                # 如果匹配失败或与今天已用过的重复，挑下一个未用过的
                if not match or match.get("name") in used_today:
                    # 找一个今天没用过的真实餐厅
                    attempts = 0
                    while attempts < len(real_restaurants):
                        candidate = real_restaurants[restaurant_idx % len(real_restaurants)]
                        restaurant_idx += 1
                        attempts += 1
                        if candidate.get("name") not in used_today:
                            match = candidate
                            break
                    if not match:
                        match = real_restaurants[0]

                used_today.add(match.get("name", ""))
                meal.name = match.get("name", meal.name)
                if match.get("address"):
                    meal.address = match["address"]
                if match.get("location"):
                    meal.location = Location(
                        longitude=match["location"]["longitude"],
                        latitude=match["location"]["latitude"]
                    )

    return plan


def _parse_response(response: str, request: TripRequest) -> TripPlan:
    """解析 Agent 响应为 TripPlan"""
    try:
        # 尝试从响应中提取 JSON
        if "```json" in response:
            json_start = response.find("```json") + 7
            json_end = response.find("```", json_start)
            json_str = response[json_start:json_end].strip()
        elif "```" in response:
            json_start = response.find("```") + 3
            json_end = response.find("```", json_start)
            json_str = response[json_start:json_end].strip()
        elif "{" in response and "}" in response:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            json_str = response[json_start:json_end]
        else:
            raise ValueError("响应中未找到 JSON 数据")

        # 解析 JSON
        data = json.loads(json_str)

        # 转换为 TripPlan 对象
        trip_plan = TripPlan(**data)

        return trip_plan

    except Exception as e:
        print(f"[警告] 解析响应失败: {str(e)}")
        print("   将使用备用方案生成计划")
        return _create_fallback_plan(request)


def _create_fallback_plan(request: TripRequest) -> TripPlan:
    """创建备用计划 (当 Agent 失败时)"""
    start_date = datetime.strptime(request.start_date, "%Y-%m-%d")

    days = []
    for i in range(request.travel_days):
        current_date = start_date + timedelta(days=i)

        day_plan = DayPlan(
            date=current_date.strftime("%Y-%m-%d"),
            day_index=i,
            description=f"第{i+1}天行程",
            transportation=request.transportation,
            accommodation=request.accommodation,
            attractions=[
                Attraction(
                    name=f"{request.city}景点{j+1}",
                    address=f"{request.city}市",
                    location=Location(longitude=116.4 + i*0.01 + j*0.005, latitude=39.9 + i*0.01 + j*0.005),
                    visit_duration=120,
                    description=f"这是{request.city}的著名景点",
                    category="景点"
                )
                for j in range(2)
            ],
            meals=[
                Meal(type="breakfast", name=f"第{i+1}天早餐", description="当地特色早餐"),
                Meal(type="lunch", name=f"第{i+1}天午餐", description="午餐推荐"),
                Meal(type="dinner", name=f"第{i+1}天晚餐", description="晚餐推荐")
            ]
        )
        days.append(day_plan)

    return TripPlan(
        city=request.city,
        start_date=request.start_date,
        end_date=request.end_date,
        days=days,
        weather_info=[],
        overall_suggestions=f"这是为您规划的{request.city}{request.travel_days}日游行程，建议提前查看各景点的开放时间。"
    )
