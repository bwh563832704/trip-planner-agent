# LangGraph 智能旅行规划助手

> 基于 LangGraph + LangChain + FastAPI + Vue 3 的智能旅行规划系统，支持对话式交互收集旅行需求，多智能体并行采集实时 POI 数据，结合 RAG 旅游攻略生成可落地的行程方案。

---

## 一、项目概述

### 核心功能

- **对话式规划**：通过自然语言聊天收集旅行需求（目的地、日期、偏好等），无需填写复杂表单
- **多智能体协作**：4 个数据收集节点并行执行，分别采集景点、天气、酒店、餐厅信息
- **RAG 增强**：基于 PDF 旅游攻略的混合检索（向量 + BM25），为规划提供深度本地知识
- **真实数据保障**：所有 POI 数据来自高德地图 API，LLM 生成后经过坐标校准和 POI 校验
- **可视化展示**：高德地图 JS API 渲染景点标记、路线规划，静态地图降级方案

### 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | Vue 3 + TypeScript + Vite + Ant Design Vue + 高德 JS API |
| 后端 | FastAPI + Python 3.11 |
| AI 框架 | LangGraph + LangChain + LangChain-OpenAI |
| 数据 | SQLite + SQLAlchemy |
| RAG | Chroma + BM25 + OpenAI Embeddings |
| 地图 | 高德地图 Web API |

---

## 二、后端架构

### 目录结构

```
backend/app/
├── api/                    # FastAPI Web 层
│   ├── main.py            # 应用入口、CORS、启动事件
│   └── routes/
│       ├── chat.py        # 对话 + 规划核心 API
│       ├── trip.py        # 直接规划 API（绕过对话）
│       ├── map.py         # 地图服务（POI/天气/路线）
│       └── poi.py         # 景点图片搜索（3km 约束）
│
├── agents/                 # AI Agent 层
│   ├── dialogue_agent.py  # 对话式信息收集 Agent
│   └── trip_planner_agent.py  # 行程规划编排 Agent
│
├── graph/                  # LangGraph 工作流
│   ├── workflow.py        # StateGraph 定义
│   ├── nodes.py           # 节点实现（采集 + 规划）
│   └── state.py           # 状态定义
│
├── services/               # 业务服务层
│   ├── amap_service.py    # 高德地图 API 封装
│   ├── image_service.py   # 景点图片搜索（坐标约束 + 类型过滤）
│   ├── llm_service.py     # LLM 单例管理
│   └── rag_service.py     # RAG 检索服务
│
├── rag/                    # RAG 系统
│   ├── base/              # 文档加载 + Embedding
│   ├── chain/             # RAG Chain（检索 + 格式化）
│   ├── pre_data/          # 分块 + 索引构建
│   └── retriever/         # 混合检索器（向量 + BM25 + RRF）
│
├── memory/                 # 会话持久化
│   ├── database.py        # SQLAlchemy 引擎
│   ├── models.py          # ORM 模型
│   └── store.py           # CRUD 操作
│
├── models/
│   └── schemas.py         # Pydantic 数据模型
│
└── middleware/
    ├── request_id.py      # 请求追踪
    └── error_handler.py   # 全局异常处理
```

---

## 三、各模块详解

### 1. API 层 (`app/api/`)

**`main.py`**
- FastAPI 应用工厂，注册所有路由、CORS、中间件
- 启动事件：验证配置、初始化数据库、打印架构信息

**`routes/chat.py`**
- **核心接口**。提供 8 个端点：
  - `POST /api/chat/` — 对话接口，调用 DialogueAgent 处理消息
  - `POST /api/chat/plan` — 触发行程规划，调用 TripPlannerAgent
  - `POST /api/chat/modify` — 修改已有计划
  - `GET /api/chat/{id}/history` — 对话历史
  - `GET /api/chat/{id}/context` — 旅行上下文 + 计划
  - `POST /api/chat/{id}/clear` — 清空消息
  - `GET /api/chat/sessions` — 会话列表
  - `DELETE /api/chat/{id}` — 删除会话

**`routes/trip.py`**
- `POST /api/trip/plan` — 直接规划（不经过对话），复用相同工作流
- `GET /api/trip/health` — 健康检查

**`routes/map.py`**
- `GET /api/map/poi` — POI 关键词搜索（高德透传）
- `GET /api/map/weather` — 天气预报
- `POST /api/map/route` — 路线规划（步行/驾车/公交）

**`routes/poi.py`**
- `GET /api/poi/photo` — 景点图片搜索，支持**坐标约束**（3km 范围）和**类型过滤**（排除餐饮、购物等非景区类型）

---

### 2. Agent 层 (`app/agents/`)

**`dialogue_agent.py`** — 对话式信息收集 Agent

- **角色**："小旅" — 旅行助手
- **核心能力**：
  1. **意图识别**：provide_info（提供信息）/ request_plan（请求规划）/ modify_plan（修改计划）/ chat（闲聊）/ query_info（查询）
  2. **信息抽取**：每轮对话调用独立 LLM 从自然语言提取结构化字段（城市、日期、交通、住宿、偏好）
  3. **智能追问**：当 7 个必填字段缺失时，生成追问引导用户补充
  4. **日期推理**："明天"→明天日期，"6月15号"→今年
  5. **自由文本累积**：收集预算限制、饮食禁忌等特殊要求

- **信息完整性检查**：7 个必填字段
  - city, start_date, end_date, travel_days, transportation, accommodation, preferences

- **双 LLM 调用设计**：
  - 第一次调用：抽取结构化信息（强制 JSON 输出）
  - 第二次调用：生成自然语言回复（含追问逻辑）

**`trip_planner_agent.py`** — 行程规划编排 Agent

- 简单包装 LangGraph 编译后的工作流 `trip_graph`
- 接收 `TripRequest`，调用 `trip_graph.ainvoke()`，返回 `TripPlan`
- 异常时返回 fallback 兜底计划

---

### 3. Graph 工作流 (`app/graph/`)

**`workflow.py`** — StateGraph 定义

```
START → fan_out ───────────────────────────────────┐
           │                                          │
           ▼                                          │
    ┌─────────────┐                                   │
    │ attraction  │  并行采集 25 个景点 POI          │
    │ weather     │  并行查询 7 天天气预报           │
    │ hotel       │  并行采集 15 个酒店 POI          │
    │ restaurant  │  并行采集 25 个餐厅 POI          │
    └──────┬──────┘                                   │
           │                                          │
           ▼                                          │
       gather（等待全部完成）─────────────────────────┘
           │
           ▼
       planner（LLM 生成行程 + 坐标校准 + POI 校验）
           │
           ▼
        END
```

- **并行设计**：attraction、weather、hotel、restaurant 4 个节点并行执行
- **gather 节点**：同步点，检查是否有数据缺失

**`nodes.py`** — 节点实现

| 节点 | 职责 | 关键操作 |
|------|------|---------|
| `attraction_node` | 景点采集 | 多关键词搜索（偏好 + "景点" + "景区"），去重，限 25 个 |
| `weather_node` | 天气采集 | 调用高德天气 API，获取 7 天预报 |
| `hotel_node` | 酒店采集 | 多关键词搜索（住宿偏好 + "酒店" + "宾馆"），去重，限 15 个 |
| `restaurant_node` | 餐厅采集 | 多关键词搜索（"特色美食/小吃/餐厅/网红餐厅/早餐"），去重，限 25 个 |
| `planner_node` | 行程生成 | RAG 检索 → LLM 生成 → JSON 解析 → 坐标校准 → POI 校验 |

**planner_node 详细流程**：

```
1. RAG 检索旅游攻略（top 3）
2. 构建超大 Prompt（含真实 POI 数据 + 天气 + RAG 结果）
3. LLM 生成行程（强制 JSON 格式）
4. 解析 JSON → TripPlan
5. _calibrate_attraction_coordinates()  # 坐标校准
6. _enforce_real_pois()                # 酒店/餐厅校验
```

**坐标校准**（`_calibrate_attraction_coordinates`）：
- 遍历每个景点的名称
- 用高德 `search_poi` 搜索真实坐标
- 用匹配度最高的 POI 坐标替换 LLM 可能编造的坐标

**POI 校验**（`_enforce_real_pois`）：
- 酒店：如果 LLM 编造的酒店名不在搜索结果中，用 round-robin 从真实酒店列表替换
- 餐厅：每餐从真实餐厅列表中选择，避免同一天重复

**`state.py`** — 状态定义

```python
class TripPlanningState(TypedDict):
    request: TripRequest        # 用户请求
    attractions: str            # 景点 JSON
    weather: str                # 天气 JSON
    hotels: str                 # 酒店 JSON
    restaurants: str            # 餐厅 JSON
    plan: TripPlan              # 最终计划
    errors: Dict[str, str]      # 错误记录
```

---

### 4. 服务层 (`app/services/`)

**`amap_service.py`** — 高德地图 API 封装

| 方法 | 高德 API | 用途 |
|------|---------|------|
| `search_poi()` | v5/place/text | 关键词搜索 POI |
| `around_search()` | v5/place/around | 周边搜索（3km 图片检索用） |
| `get_weather()` | v3/weather/weatherInfo | 天气预报 |
| `plan_route()` | v3/direction/* | 路线规划 |
| `geocode()` | v3/geocode/geo | 地址转坐标 |
| `is_scenic_type()` | — | 判断 POI 类型是否为风景名胜 |
| `is_excluded_type()` | — | 判断是否为餐饮/购物等非景区类型 |

- 统一封装 v3/v5 API 版本差异
- `_search_poi_impl()` / `_get_weather_impl()` 供 graph nodes 直接调用

**`image_service.py`** — 景点图片搜索

- **核心方法**：`search_photos(query, city, count, location)`
- **坐标约束**：如提供坐标，使用 `around_search` 在 **3km 范围内**搜索
- **混合查询**：关键词搜索 + 风景名胜类型搜索（`110000|110100|110200`）
- **类型过滤**：排除餐饮（05）、购物（06）、生活服务（07）等类型
- **名称过滤**：排除"便利店/餐厅/药店"等关键词
- **文字图过滤**：排除标题含"菜单/价目表/招聘"的图片

**`llm_service.py`** — LLM 单例管理

- `get_llm()`：ChatOpenAI 单例，支持多提供商（通过 base_url）
- 配置：temperature=0.7, max_tokens=4096

**`rag_service.py`** — RAG 检索入口

- `search_travel_guides(city, query, top_k)`：便捷检索函数
- 懒加载：首次调用时检查索引，不存在则自动构建

---

### 5. RAG 系统 (`app/rag/`)

**架构**：文档加载 → 分块 → 双索引（向量 + BM25）→ 混合检索 → 格式化注入

| 模块 | 文件 | 职责 |
|------|------|------|
| 文档加载 | `base/document_loader.py` | PyMuPDF 加载 PDF，从文件名/路径提取城市、地区元数据 |
| Embedding | `base/embedding.py` | OpenAI `text-embedding-3-small` |
| 分块 | `pre_data/chunker.py` | RecursiveCharacterTextSplitter，1024 字符/块，150 重叠，中文分隔符优先 |
| 索引构建 | `pre_data/processor.py` | 构建 Chroma 向量索引 + BM25 索引，保存到 `chroma_db/` |
| 混合检索 | `retriever/hybrid.py` | Embedding 语义检索 + BM25 关键词检索 + RRF 融合（k=60） |
| 检索链 | `chain/rag_chain.py` | 高层封装：search → format_results，输出 Markdown 格式攻略 |

**数据源**：`pdf_data/` 目录下的 PDF 旅游攻略（如 `2025中国自助游.pdf`、各地区攻略）

---

### 6. 会话持久化 (`app/memory/`)

**数据库**：SQLite (`data/memory.db`)

| 表 | 字段 | 用途 |
|----|------|------|
| `sessions` | session_id, status, created_at, updated_at | 会话生命周期管理 |
| `messages` | role, content, message_type, created_at | 对话历史 |
| `trip_contexts` | city, dates, transportation, preferences, plan_json, status | 提取的旅行信息 + 生成的计划 |

**状态流转**：`collecting` → `ready`（信息完整）→ `planning`（规划中）→ `completed`

**`store.py`** — MemoryStore 提供高层 API：
- 会话：创建、获取、更新状态、删除
- 消息：追加、获取历史、清空
- 旅行上下文：更新字段、保存计划

---

### 7. 数据模型 (`app/models/schemas.py`)

**核心模型**：

```python
TripRequest          # 输入：城市、日期、天数、交通、住宿、偏好
TripPlan             # 输出：城市、日期、天数计划、天气、预算
  └─ DayPlan         # 每天：日期、景点、酒店、三餐
       ├─ Attraction  # 景点：名称、地址、坐标、游览时长、门票
       ├─ Hotel       # 酒店：名称、地址、坐标、价格、评分
       ├─ Meal        # 餐饮：类型、名称、地址、预估费用
       └─ WeatherInfo # 天气：日期、天气、温度、风力
  └─ Budget          # 预算：门票、酒店、餐饮、交通、总费用
```

---

## 四、前端架构

```
frontend/src/
├── main.ts              # Vue 应用入口：createApp + router + Antd
├── App.vue              # 根布局：导航栏 + router-view + 页脚
├── types/
│   └── index.ts         # TypeScript 接口定义
├── services/
│   └── api.ts           # Axios 客户端 + 所有 API 调用
└── views/
    ├── Home.vue         # 主页：左侧聊天 + 右侧表单
    ├── Result.vue       # 结果页：行程展示 + 高德地图 + 景点图片
    └── History.vue      # 历史页：会话列表
```

### 各页面职责

**`Home.vue`**（对话规划主界面）
- 左侧聊天面板：消息列表、输入框、发送按钮
- 右侧旅行表单：目的地、日期选择器、天数、交通方式、住宿类型、偏好标签、额外需求
- 进度条：显示信息收集进度
- 点击"生成计划" → 调用 `/api/chat/plan` → 存储到 sessionStorage → 跳转到 Result

**`Result.vue`**（行程展示）
- 侧边导航：概览 / 预算 / 地图 / 每日行程 / 天气
- 高德地图 JS API：景点标记、路线连线、信息窗
- 景点图片：异步加载，传入坐标进行 3km 约束搜索
- 静态地图降级：JS API 失败时显示静态地图图片

**`History.vue`**（历史记录）
- 会话卡片网格：城市、天数、状态、日期
- 点击查看计划 / 继续对话
- 删除确认

### 状态管理

- **无 Vuex/Pinia**：使用 Vue 3 Composition API reactive
- **服务端为主**：会话状态存 SQLite，前端通过 API 同步
- **客户端辅助**：`sessionStorage` 仅存 `tripPlan`（Home → Result 传递）和 `sessionId`

---

## 五、Agent 运行流程

### 完整流程图

```
┌─────────────┐     ┌─────────────────────────────────────────┐
│   用户打开   │────▶│           前端 Home.vue                  │
│   首页      │     │  ┌──────────────┐  ┌──────────────────┐ │
└─────────────┘     │  │   聊天面板    │  │    旅行表单       │ │
                    │  │  (Dialogue)  │  │  (Trip Info Form) │ │
                    │  └──────┬───────┘  └──────────────────┘ │
                    └─────────┼─────────────────────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │ POST /api/chat/ │
                    └────────┬────────┘
                             │
                             ▼
         ┌───────────────────────────────────┐
         │      DialogueAgent（对话Agent）    │
         │                                   │
         │  ① _extract_info_with_llm()      │
         │     → 抽取结构化字段（强制JSON）   │
         │                                   │
         │  ② _generate_response()          │
         │     → 生成自然语言回复 + 追问      │
         │                                   │
         │  ③ 存入 SQLite（trip_contexts）  │
         │                                   │
         │  ④ 检查完整性（7个必填字段）      │
         │     → 不完整：返回追问            │
         │     → 完整：按钮亮起              │
         └───────────────────────────────────┘
                              │
              （信息收集完成，用户点击"生成计划"）
                              │
                              ▼
                    ┌─────────────────┐
                    │POST /api/chat/plan│
                    └────────┬────────┘
                             │
                             ▼
         ┌───────────────────────────────────┐
         │   TripPlannerAgent（规划Agent）    │
         │                                   │
         │  ① 读取 SQLite 中的旅行上下文     │
         │     → 构造 TripRequest            │
         │                                   │
         │  ② trip_graph.ainvoke()          │
         │                                   │
         └───────────────────────────────────┘
                             │
                             ▼
         ┌───────────────────────────────────┐
         │         LangGraph 工作流            │
         │                                   │
         │  ┌────────┐                       │
         │  │ fan_out│ ──▶ 触发4个并行节点   │
         │  └────┬───┘                       │
         │       │                           │
         │  ┌────┴────────────┐              │
         │  │  PARALLEL       │              │
         │  │                 │              │
         │  │ ① attraction_node              │
         │  │    多关键词搜索景点（高德API）   │
         │  │    去重，限25个                 │
         │  │                 │              │
         │  │ ② weather_node                │
         │  │    查询天气预报（高德API）       │
         │  │                 │              │
         │  │ ③ hotel_node                  │
         │  │    多关键词搜索酒店（高德API）   │
         │  │    去重，限15个                 │
         │  │                 │              │
         │  │ ④ restaurant_node             │
         │  │    多关键词搜索餐厅（高德API）   │
         │  │    去重，限25个                 │
         │  │                 │              │
         │  └────┬────────────┘              │
         │       │                           │
         │  ┌────┴───┐                       │
         │  │ gather │ 等待全部完成          │
         │  └────┬───┘                       │
         │       │                           │
         │  ┌────┴────────┐                  │
         │  │ planner_node │                  │
         │  │              │                  │
         │  │ ① RAG检索   │                  │
         │  │   search_travel_guides()       │
         │  │   → 混合检索（向量+BM25+RRF）  │
         │  │   → top 3 攻略片段             │
         │  │              │                  │
         │  │ ② 构建Prompt │                  │
         │  │   真实POI数据 + 天气 + 攻略    │
         │  │   + 严格JSON格式要求           │
         │  │              │                  │
         │  │ ③ LLM生成   │                  │
         │  │   get_llm().ainvoke()          │
         │  │   → 返回JSON格式行程           │
         │  │              │                  │
         │  │ ④ 解析JSON   │                  │
         │  │   → TripPlan 对象              │
         │  │              │                  │
         │  │ ⑤ 坐标校准   │                  │
         │  │   _calibrate_attraction_coords │
         │  │   用高德POI搜索修正LLM坐标     │
         │  │              │                  │
         │  │ ⑥ POI校验   │                  │
         │  │   _enforce_real_pois           │
         │  │   酒店/餐厅替换为真实数据      │
         │  └──────────────┘                  │
         └───────────────────────────────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │  存入 SQLite    │
                    │  trip_contexts  │
                    └────────┬────────┘
                             │
                             ▼
                    ┌─────────────────┐
                    │  返回 TripPlan   │
                    └────────┬────────┘
                             │
                             ▼
         ┌───────────────────────────────────┐
         │          前端 Result.vue           │
         │                                   │
         │  ① 从 sessionStorage 读取计划    │
         │  ② 渲染行程概览 + 每日详情       │
         │  ③ 加载高德地图，标记景点        │
         │  ④ 异步加载景点图片（带坐标约束） │
         │  ⑤ 展示预算、天气信息             │
         └───────────────────────────────────┘
```

---

### 关键设计决策

**1. 为什么用 LangGraph 而不是单 Agent？**

- 数据收集（4 个 API 调用）和行程生成（LLM 推理）是天然分离的
- 4 个数据节点互相独立，可以**并行执行**（最大 I/O 并发）
- 工作流的可视化便于调试和扩展

**2. 为什么数据节点直接调 API 而不是让 LLM 调？**

- 直接调用保证数据**真实可验证**
- LLM 调用工具存在幻觉风险（编造景点名、地址）
- 提取真实坐标用于后续地图展示

**3. 为什么需要二次校准？**

- Planner 是纯 LLM 节点，虽然 Prompt 要求"使用真实坐标"，但 LLM 不保证 100% 遵守
- 可能四舍五入坐标、编造坐标、或简化景点名导致坐标偏移
- 校准逻辑：用景点名称搜索高德 POI → 取最匹配结果 → 替换坐标

**4. RAG 的价值是什么？**

- 高德 API 提供的是**结构化 POI 数据**（名称、地址、坐标）
- RAG 提供的是**深度攻略知识**（小众景点、当地特色体验、美食推荐）
- 两者互补：API 保真实，RAG 保深度

**5. 图片搜索为什么做坐标约束？**

- 高德 POI 关键词搜索不限范围，可能命中同名的餐饮店、小卖部
- 传入真实坐标后使用 `around_search`（3km 半径），确保图片来自目标景区附近
- 叠加类型过滤（风景名胜）和名称过滤（排除商业设施）

---

## 六、运行方式

### 后端

```bash
cd backend
pip install -r requirements.txt
python run.py
# 服务启动在 http://localhost:8050
```

### 前端

```bash
cd frontend
npm install
npm run dev
# 服务启动在 http://localhost:5173
```

### 构建 RAG 索引（首次运行）

```bash
cd backend/models/rag
python build_index.py
```

---