# 后端 API 文档

> 本文档列出所有对外暴露的 HTTP API 和内部服务调用关系。

---

## 一、API 概览

| 前缀 | 文件 | 用途 | 调用方 |
|------|------|------|--------|
| `/api/chat/*` | `routes/chat.py` | 对话式旅行规划 | 前端 |
| `/api/trip/*` | `routes/trip.py` | 直接旅行规划 | 前端 |
| `/api/map/*` | `routes/map.py` | 地图服务（POI/天气/路线） | 前端 |
| `/api/poi/*` | `routes/poi.py` | 景点图片搜索 | 前端 |
| `/` `/health` | `main.py` | 应用信息/健康检查 | 前端/监控 |

---

## 二、Chat API（对话式规划）

**前缀**: `/api/chat`

### 1. 发送对话消息
```
POST /api/chat/
```
**Body**:
```json
{
  "session_id": "可选，首次对话不传",
  "message": "我想去北京玩"
}
```
**功能**: 分析用户意图、提取旅行信息、管理对话状态
**调用方**: 前端对话页面

### 2. 从对话生成旅行计划
```
POST /api/chat/plan
```
**Body**:
```json
{
  "session_id": "会话ID"
}
```
**功能**: 当对话中收集的信息完整后，调用 LangGraph 工作流生成行程
**调用方**: 前端（信息收集完成后自动调用）

### 3. 修改旅行计划
```
POST /api/chat/modify
```
**Body**:
```json
{
  "session_id": "会话ID",
  "message": "把第二天的故宫改成颐和园"
}
```
**功能**: 对已有计划提出修改要求
**调用方**: 前端修改按钮

### 4. 获取对话历史
```
GET /api/chat/{session_id}/history
```
**功能**: 获取指定会话的对话记录
**调用方**: 前端历史面板

### 5. 获取旅行上下文
```
GET /api/chat/{session_id}/context
```
**功能**: 获取已收集的旅行信息 + 生成的计划
**调用方**: 前端上下文展示

### 6. 清空对话消息
```
POST /api/chat/{session_id}/clear
```
**功能**: 清空对话消息，保留旅行上下文
**调用方**: 前端清空按钮

### 7. 获取所有会话列表
```
GET /api/chat/sessions
```
**功能**: 列出所有旅行规划会话
**调用方**: 前端历史记录页面

### 8. 删除会话
```
DELETE /api/chat/{session_id}
```
**功能**: 删除会话及其所有数据
**调用方**: 前端删除按钮

---

## 三、Trip API（直接规划）

**前缀**: `/api/trip`

### 1. 直接生成旅行计划
```
POST /api/trip/plan
```
**Body**:
```json
{
  "city": "北京",
  "start_date": "2025-07-01",
  "end_date": "2025-07-03",
  "travel_days": 3,
  "transportation": "公共交通",
  "accommodation": "经济型酒店",
  "preferences": ["历史文化", "美食"],
  "free_text_input": ""
}
```
**功能**: 跳过对话，直接根据参数生成行程（复用和 `/chat/plan` 相同的工作流）
**调用方**: 前端直接规划表单

### 2. 健康检查
```
GET /api/trip/health
```
**功能**: 检查旅行规划服务状态
**调用方**: 前端/监控

---

## 四、Map API（地图服务）

**前缀**: `/api/map`

### 1. 搜索 POI
```
GET /api/map/poi?keywords=故宫&city=北京
```
**功能**: 根据关键词搜索兴趣点
**调用方**: 前端地图搜索

### 2. 查询天气
```
GET /api/map/weather?city=北京
```
**功能**: 获取城市天气预报
**调用方**: 前端天气展示

### 3. 规划路线
```
POST /api/map/route
```
**Body**:
```json
{
  "origin_address": "天安门",
  "destination_address": "故宫",
  "origin_city": "北京",
  "destination_city": "北京",
  "route_type": "walking"
}
```
**功能**: 规划两点间路线（步行/驾车/公交）
**调用方**: 前端路线规划

### 4. 健康检查
```
GET /api/map/health
```
**功能**: 检查地图服务状态
**调用方**: 前端/监控

---

## 五、POI API（景点图片）

**前缀**: `/api/poi`

### 1. 获取景点图片 ⭐
```
GET /api/poi/photo?name=故宫&city=北京&longitude=116.397&latitude=39.916
```
**参数**:
- `name` (required): 景点名称
- `city` (optional): 城市名称
- `longitude` (optional): 景点经度，用于 3km 范围约束
- `latitude` (optional): 景点纬度，用于 3km 范围约束

**功能**: 搜索景点图片，支持坐标约束（优先搜索目标坐标 3km 范围内的 POI 图片）
**调用方**: 前端结果页景点卡片
**实现逻辑**:
1. 如有坐标，使用 `around_search` 在 3km 范围内搜索关键词匹配的 POI
2. 同时搜索风景名胜类型（`110000|110100|110200`）的 POI
3. 过滤餐饮、购物、生活服务类 POI
4. 过滤名称含"便利店/餐厅/药店"等的 POI
5. 过滤图片标题含"菜单/价目表/招聘"等文字图
6. 按名称匹配度 + 风景名胜类型 + 有图片 综合排序

---

## 六、应用级路由

**文件**: `main.py`

### 1. 根路径
```
GET /
```
**返回**: 应用名称、版本、状态

### 2. 健康检查
```
GET /health
```
**返回**: 服务健康状态

---

## 七、内部服务调用关系

### 数据流

```
前端请求
    │
    ├─→ Chat Routes ──→ DialogueAgent (对话提取)
    │                      │
    │                      └─→ MemoryStore (会话持久化)
    │
    ├─→ Chat/Trip Plan ──→ TripPlannerAgent
    │                         │
    │                         ├─→ attraction_node ──→ 高德 search_poi
    │                         ├─→ weather_node ─────→ 高德 weather
    │                         ├─→ hotel_node ───────→ 高德 search_poi
    │                         ├─→ restaurant_node ──→ 高德 search_poi
    │                         │      (4个节点并行执行)
    │                         │
    │                         ├─→ gather_node (汇总)
    │                         │
    │                         └─→ planner_node
    │                                ├─→ search_travel_guides (RAG)
    │                                ├─→ LLM 生成行程
    │                                ├─→ _calibrate_attraction_coordinates (坐标校准)
    │                                └─→ _enforce_real_pois (酒店/餐厅校验)
    │
    ├─→ Map Routes ──→ AmapService (直接调用高德 API)
    │
    └─→ POI Routes ──→ ImageService ──→ AmapService
```

### 核心服务

| 服务 | 文件 | 职责 |
|------|------|------|
| `AmapService` | `services/amap_service.py` | 封装高德地图 API（POI 搜索、周边搜索、天气、路线规划） |
| `ImageService` | `services/image_service.py` | 图片搜索（基于高德 POI，支持坐标约束和类型过滤） |
| `LLMService` | `services/llm_service.py` | LLM 实例管理 |
| `RAGService` | `services/rag_service.py` | RAG 检索（旅游攻略 PDF 索引） |

---

## 八、注意：死代码清单

以下代码已定义但**从未被调用**:

| 代码 | 位置 | 说明 |
|------|------|------|
| ~~`amap_search_poi`~~ (已清理) | ~~`amap_service.py`~~ | ~~LangChain Tool 包装，未使用~~ |
| ~~`amap_get_weather`~~ (已清理) | ~~`amap_service.py`~~ | ~~同上~~ |
| ~~`get_langchain_tools()`~~ (已清理) | ~~`amap_service.py`~~ | ~~返回上述工具~~ |
| ~~`get_static_map()`~~ (已清理) | ~~`amap_service.py`~~ | ~~静态地图 URL 生成~~ |
| ~~`get_photo_url()`~~ (已清理) | ~~`image_service.py`~~ | ~~获取单张图片~~ |
| ~~`get_photos_by_name()`~~ (已清理) | ~~`image_service.py`~~ | ~~根据名称获取图片~~ |
| ~~`reset_llm()`~~ (已清理) | ~~`llm_service.py`~~ | ~~重置 LLM 实例~~ |
| ~~`reset_rag()`~~ / ~~`rebuild_index()`~~ (已清理) | ~~`rag_service.py`~~ | ~~RAG 索引管理~~ |

> 当前架构中，数据收集节点**直接调用**服务函数（非 HTTP），而非通过 Agent 工具链。已清理未使用的 LangChain Tool 包装代码。
