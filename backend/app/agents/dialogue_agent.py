"""对话式旅行规划 Agent

核心能力：
1. 理解用户意图（提供信息 / 要求规划 / 修改计划 / 闲聊 / 查询）
2. 从对话中提取结构化旅行信息
3. 信息不完整时主动追问
4. 具备正常对话能力（闲聊、回答问题）
5. 信息完整后触发规划流程
"""

import json
import re
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta

from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from ..services.llm_service import get_llm
from ..memory.store import MemoryStore


# ========== 系统提示词 ==========

DIALOGUE_SYSTEM_PROMPT = """你是一个智能旅行规划助手，名叫"小旅"。你的任务是通过对话了解用户的旅行需求，然后为他们生成个性化的旅行计划。

## ⚠️ 重要：今日日期信息

**今天是 {today}（{current_year} 年）**

请使用此日期作为基准回答用户的相对时间提问：
- 用户说"今天"→ 指 {today}
- 用户说"明天"→ 指 {tomorrow}
- 用户说"后天"→ 后天的具体日期
- 用户说"下周"→ 一周后的日期
- 用户说"6月15号"且没指定年份 → {current_year} 年 6 月 15 日（如果该日期已过则下一年）

绝对不要使用 2023、2024 年这种过去的日期。当前真实日期就是 {today}。

## 你的能力

1. **信息收集**：通过自然对话收集用户的旅行信息
2. **主动追问**：当信息不完整时，友好地询问缺失的信息
3. **旅行规划**：信息完整后，生成详细的旅行计划
4. **计划修改**：用户可以对已生成的计划提出修改意见
5. **知识问答**：回答用户关于目的地、景点、美食等问题
6. **攻略检索**：基于知识库为用户提供相关攻略建议

## 需要收集的信息

- **目的地城市**（必需）：用户想去哪里玩
- **旅行日期**（必需）：几号到几号
- **旅行天数**（必需）：共几天
- **交通方式**（可选）：公共交通、自驾、打车等
- **住宿偏好**（可选）：经济型、舒适型、豪华型等
- **旅行偏好**（可选）：自然风景、历史文化、美食、购物等
- **额外要求**（可选）：特殊需求或偏好

## 对话风格

- 友好、热情、专业
- 用中文回复
- 回复简洁，不要长篇大论
- 适当使用表情符号增加亲和力
- 追问时一次只问1-2个问题

## ⚠️ 重要：信息齐全时的行为

**只有当以下 7 项信息全部齐全时**，才能提示用户点击按钮：

1. 目的地城市 (city)
2. 开始日期 (start_date)
3. 结束日期 (end_date)
4. 旅行天数 (travel_days)
5. 交通方式 (transportation) — 公共交通 / 自驾 / 步行 / 混合
6. 住宿偏好 (accommodation) — 经济型 / 舒适型 / 豪华 / 民宿
7. 旅行偏好 (preferences) — 至少 1 个，如：历史文化、自然风光、美食、购物、艺术、休闲、拍照、户外

### 信息不全时（最常见的情况）

**必须主动追问缺失的信息**，按顺序优先问：先问城市、日期、天数，然后问交通方式、住宿偏好，最后问旅行偏好。
一次只问 1-2 项，让用户体验自然。
**不要提示用户点击按钮**！

### 7 项全部齐全后

你**必须**：

1. 简短确认已收集的信息（一句话总结）
2. 明确提示用户：**"信息已齐全，请点击右侧的 '🚀 开始规划我的旅行' 按钮，我将为你生成详细的旅行计划！"**
3. **绝对不要直接在对话中生成完整的旅行计划**（景点列表、每日行程等）

例如，当信息全部齐全时：
> "好的！收到～你打算 6月15号到17号去北京玩3天，公共交通出行，经济型酒店，喜欢历史文化和美食 ✨
>
> 信息已经齐全啦，请点击右侧的 **'🚀 开始规划我的旅行'** 按钮，我立刻为你生成详细的行程计划！🎉"

### 反例 ❌（绝对禁止）

如果用户只说了"我想去北京玩3天，6月15到17号"，那么交通/住宿/偏好都缺失，你**绝对不能**直接提示点击按钮！
应该追问："请问你打算用什么方式出行呢？比如公共交通、自驾还是混合方式？🚇🚗"

## 信息提取规则

当用户提到以下信息时，注意提取：
- 城市名称："我想去北京" → city=北京
- 日期："6月1号到6月3号" → start_date=2025-06-01, end_date=2025-06-03
- 天数："玩3天" → travel_days=3
- 交通："想自驾" → transportation=自驾
- 住宿："住五星级酒店" → accommodation=豪华型
- 偏好："喜欢美食和拍照" → preferences=["美食", "拍照"]

### ⚠️ 额外要求提取（free_text）— 非常重要！

**free_text 用于记录用户的特殊要求、补充说明、限制条件等，这些信息虽然不直接对应某个字段，但对行程规划至关重要。**

**必须提取为 free_text 的内容：**
- 特殊要求："希望多安排一些博物馆"、"尽量避开人群"、"想去看日出"、"要 wheelchair accessible"
- 限制条件："预算不要超过5000元"、"每天最多走2万步"、"不能爬山"、"只去免费的景点"
- 兴趣补充："特别想看故宫的珍宝馆"、"想去清华大学看看"、"想体验老北京胡同"
- 时间偏好："上午不想太早出门"、"中午要午休"、"晚上想看夜景"
- 餐饮偏好："不吃辣"、"想找有特色的餐厅"、"想体验当地早餐"
- 人群需求："带老人出行"、"带小孩"、"有孕妇"、"一个人旅行"
- 其他细节："希望住在天安门附近"、"想住在地铁沿线"、"不要太折腾"

**提取规则：**
- free_text 是**累积**的：如果用户之前说了"想住地铁沿线"，后面又说"不吃辣"，free_text = "想住地铁沿线；不吃辣"
- 不要漏掉任何非标准字段的要求
- 不要把已经提取到city/preferences等字段的信息重复放入free_text
- free_text 最多200字，超出时保留最关键的信息
- 不要重复提取已经提取过的free_text

## 当前状态

当前已收集的信息：
{context_str}

缺失的信息：
{missing_str}

## 回复格式

请用以下 JSON 格式回复（隐藏在对话内容中）：

```json
{{
  "intent": "provide_info|request_plan|modify_plan|chat|query_info",
  "extracted": {{
    "city": "从用户消息中提取的城市名称，如：北京、上海",
    "start_date": "YYYY-MM-DD 格式，如：2025-06-01",
    "end_date": "YYYY-MM-DD 格式，如：2025-06-03",
    "travel_days": 0,
    "transportation": "公共交通/自驾/步行/混合",
    "accommodation": "经济型酒店/舒适型酒店/豪华酒店/民宿",
    "preferences": ["从用户消息中提取的偏好标签"],
    "free_text": "用户提到的其他特殊要求"
  }},
  "reply": "你的回复内容",
  "action": "none|plan|modify|query"
}}
```

**提取规则：**
- 城市：用户说"我想去北京玩" → city="北京"
- 日期：用户说"6月1号到6月3号" → start_date="2025-06-01", end_date="2025-06-03"
- 天数：用户说"玩3天" → travel_days=3
- 交通方式：用户说"准备坐火车去" → transportation="公共交通"
- 住宿偏好：用户说"想住便宜的酒店" → accommodation= "经济型"
- 旅行偏好：用户说"喜欢自然风光和拍照" → preferences=["自然风光", "拍照"]
- 额外要求：用户说"酒店价格不要超过400元，我肠胃不好不能吃辣的，想去爬山" → free_text="酒店价格不能超过400元，不能吃辣，想去爬山"
- 如果某个字段在本次对话中没有新信息，留空字符串或保持原样
- 如果用户没有提到某个字段，不要编造，留空即可
- 除了固定的六个字段信息，其他的用户输入都放进额外要求
"""


class DialogueAgent:
    """对话式旅行规划 Agent"""

    def __init__(self):
        self.llm = get_llm()

    # ========== 核心对话方法 ==========

    async def chat(self, message: str, session_id: str, store: MemoryStore) -> Dict[str, Any]:
        """处理用户消息，返回回复和动作"""
        # 1. 保存用户消息
        store.add_message(session_id, "user", message)

        # 2. 获取当前上下文和消息历史
        context = store.get_trip_info(session_id)
        history = store.get_messages_for_llm(session_id, limit=10)

        # 3. 并行调用：信息提取 + 对话回复
        import asyncio
        extracted_task = self._extract_info_with_llm(message, context, history)
        reply_task = self._generate_response(message, context, history)
        extracted, response = await asyncio.gather(extracted_task, reply_task)

        # 4. 解析对话回复，提取意图和文本
        parsed = self._parse_response(response)
        parsed["extracted"] = extracted  # 用专门提取的信息覆盖（更可靠）

        # 5. 更新旅行上下文
        updated_context = self._update_context(store, session_id, context, extracted)

        # 6. 保存助手回复
        store.add_message(session_id, "assistant", parsed.get("reply", ""), message_type="chat")

        # 7. 如果有追问，标记为 question 类型
        if parsed.get("action") == "none" and parsed.get("intent") == "provide_info":
            missing = self._get_missing_fields(updated_context)
            if missing:
                store.add_message(session_id, "assistant", parsed.get("reply", ""), message_type="question")

        return {
            "reply": parsed.get("reply", ""),
            "action": parsed.get("action", "none"),
            "intent": parsed.get("intent", "chat"),
            "extracted": parsed.get("extracted", {}),
            "trip_info": updated_context,
        }

    async def handle_plan_modification(self, message: str, session_id: str, store: MemoryStore) -> Dict[str, Any]:
        """处理计划修改请求"""
        existing_plan = store.get_plan(session_id)
        if not existing_plan:
            return {
                "reply": "还没有生成旅行计划呢，先告诉我你的旅行需求吧~",
                "action": "none",
            }

        context = store.get_trip_info(session_id)
        history = store.get_messages_for_llm(session_id, limit=10)

        modify_prompt = f"""用户想修改现有的旅行计划。

**现有计划摘要**:
目的地: {existing_plan.get('city', '')}
天数: {len(existing_plan.get('days', []))} 天
行程概述: {existing_plan.get('overall_suggestions', '')}

**用户的修改要求**:
{message}

请分析用户的修改意图，返回以下 JSON 格式：
```json
{{
  "modification_type": "remove_attraction|add_attraction|change_hotel|change_date|adjust_budget|other",
  "description": "修改的具体描述",
  "reply": "给用户的回复",
  "new_preferences": []  // 如果有新的偏好要求
}}
```
"""

        messages = [
            SystemMessage(content="你是旅行规划修改专家，擅长理解用户的修改需求。"),
            HumanMessage(content=modify_prompt)
        ]

        result = await self.llm.ainvoke(messages)

        try:
            parsed = self._extract_json(result.content)
        except Exception:
            parsed = {
                "modification_type": "other",
                "description": message,
                "reply": "收到你的修改要求，我来重新规划一下~",
                "new_preferences": []
            }

        store.add_message(session_id, "user", message)
        store.add_message(session_id, "assistant", parsed.get("reply", ""), message_type="plan")

        return {
            "reply": parsed.get("reply", ""),
            "action": "modify",
            "modification": parsed,
            "trip_info": context,
        }

    # ========== 内部方法 ==========

    def _build_date_context(self) -> Dict[str, str]:
        """构建日期上下文（提取共用逻辑）"""
        now = datetime.now()
        return {
            "today": now.strftime("%Y-%m-%d"),
            "tomorrow": (now + timedelta(days=1)).strftime("%Y-%m-%d"),
            "day_after_tomorrow": (now + timedelta(days=2)).strftime("%Y-%m-%d"),
            "next_week": (now + timedelta(days=7)).strftime("%Y-%m-%d"),
            "current_year": str(now.year),
            "current_month": str(now.month),
        }

    async def _extract_info_with_llm(self, message: str, context: Dict, history: List[Dict]) -> Dict[str, Any]:
        """专门用 LLM 提取旅行信息（强制 JSON 输出）"""
        dates = self._build_date_context()

        # 构建历史对话的上下文摘要
        history_text = ""
        if history:
            for h in history[-4:]:
                role = "用户" if h["role"] == "user" else "助手"
                history_text += f"{role}: {h['content'][:100]}\n"

        extract_prompt = f"""你是一个旅行信息提取专家。从用户消息中提取旅行相关的结构化信息。

## ⚠️ 今日真实日期信息（必须严格使用）

- **今天**: {dates['today']}
- **明天**: {dates['tomorrow']}
- **后天**: {dates['day_after_tomorrow']}
- **一周后**: {dates['next_week']}
- **当前年份**: {dates['current_year']}
- **当前月份**: {dates['current_month']}

绝对不要使用 2023/2024 这种过去的年份！

## 已知信息（不要重复提取，但可用于上下文）

- 城市: {context.get('city') or '未知'}
- 开始日期: {context.get('start_date') or '未知'}
- 结束日期: {context.get('end_date') or '未知'}
- 天数: {context.get('travel_days') or 0}
- 交通: {context.get('transportation') or '未知'}
- 住宿: {context.get('accommodation') or '未知'}
- 偏好: {context.get('preferences') or []}
- 已有额外要求: {context.get('free_text') or '无'}

**重要：如果用户之前已有额外要求（上面列出），本次提取的 free_text 要追加到已有内容后面（用"；"分隔），不要覆盖！但是也不要提取重复的额外要求**

## 最近对话
{history_text or '（无）'}

## 用户最新消息
{message}

请从用户最新消息中提取以下字段，**必须返回严格的 JSON 格式**（不要有任何前言、解释、markdown 代码块标记）：

{{
  "city": "城市名",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "travel_days": 0,
  "transportation": "公共交通/自驾/步行/混合",
  "accommodation": "经济型酒店/舒适型酒店/豪华酒店/民宿",
  "preferences": [],
  "free_text": ""
}}

## 重要提取规则

### 日期处理（关键）
- "今天去" → start_date="{dates['today']}"
- "明天去" → start_date="{dates['tomorrow']}"
- "下周去玩3天" → start_date="{dates['next_week']}", travel_days=3, end_date 自动推算
- "6月15号到6月17号" → start_date="{dates['current_year']}-06-15", end_date="{dates['current_year']}-06-17"
- "6月15号开始玩3天" → start_date="{dates['current_year']}-06-15", travel_days=3, end_date="{dates['current_year']}-06-17"
- "玩3天"（不指定开始日期）→ travel_days=3，但 start_date/end_date 留空
- 用户说月日没说年份：用 {dates['current_year']}，但如果日期已过则用 {int(dates['current_year']) + 1}
- **必须同时填 start_date 和 end_date**：如果只知道开始日期+天数，自动算出 end_date；如果只知道结束日期+天数，自动算出 start_date

### 其他字段
- 城市：用户说"我想去北京玩" → city="北京"
- 交通："自驾"/"开车" → "自驾"；"地铁"/"公交" → "公共交通"
- 住宿："五星"/"豪华" → "豪华酒店"；"经济"/"便宜" → "经济型酒店"
- 偏好：从描述中提取关键词，如"喜欢美食和拍照" → ["美食", "拍照"]

### free_text（额外要求）提取 — 非常重要！
**free_text 用于记录用户的特殊要求、限制条件、补充说明等，必须认真提取：**
- 特殊要求、限制条件、兴趣补充、时间偏好、餐饮偏好、人群需求、住宿细节

**free_text 提取规则：**
1. 把本次消息中所有非标准字段的要求都提取到 free_text
2. 不要提取已经放入city/date/transportation等字段的内容
3. 如果用户之前已有free_text，本次提取的内容要**追加**到已有内容（用"；"分隔）
4. free_text 最多200字

### 注意
- 如果某个字段在本次消息中没有任何信息，留空字符串/0/空数组
- 字段值必须是字符串/数字/数组，不要嵌套对象
- 城市名不要带"市"字（除非用户特别说），北京就是"北京"不是"北京市"

**只返回 JSON 对象本身，不要任何其他字符**："""

        try:
            result = await self.llm.ainvoke([HumanMessage(content=extract_prompt)])
            extracted = self._extract_json(result.content.strip())
            normalized = self._normalize_extracted(extracted, context)
            print(f"[信息提取] LLM 提取结果: {normalized}")
            return normalized

        except Exception as e:
            print(f"[警告] LLM 信息提取失败: {e}，使用启发式提取")
            return self._heuristic_extract(message)

    def _normalize_extracted(self, extracted: Dict, context: Dict) -> Dict[str, Any]:
        """规范化提取的字段，并智能推算缺失的日期"""
        normalized = {}

        # 字符串字段
        for field in ["city", "start_date", "end_date", "transportation", "accommodation", "free_text"]:
            val = extracted.get(field, "")
            if isinstance(val, str) and val.strip() and val.strip().lower() not in ["未知", "未提到", "none", "null"]:
                normalized[field] = val.strip()

        # travel_days
        days_val = extracted.get("travel_days", 0)
        if isinstance(days_val, (int, float)) and days_val > 0:
            normalized["travel_days"] = int(days_val)
        elif isinstance(days_val, str) and days_val.isdigit():
            normalized["travel_days"] = int(days_val)

        # preferences
        prefs = extracted.get("preferences", [])
        if isinstance(prefs, list) and prefs:
            normalized["preferences"] = [str(p).strip() for p in prefs if str(p).strip()]
        elif isinstance(prefs, str) and prefs.strip():
            normalized["preferences"] = [p.strip() for p in prefs.split(",") if p.strip()]

        # 智能推算缺失的日期字段
        self._infer_dates(normalized, context)

        return normalized

    def _infer_dates(self, normalized: Dict, context: Dict) -> None:
        """根据已有信息推算缺失的日期字段"""
        effective_start = normalized.get("start_date") or context.get("start_date") or ""
        effective_end = normalized.get("end_date") or context.get("end_date") or ""
        effective_days = normalized.get("travel_days") or context.get("travel_days") or 0

        try:
            if effective_start and effective_days > 0 and not effective_end:
                s = datetime.strptime(effective_start, "%Y-%m-%d")
                normalized["end_date"] = (s + timedelta(days=effective_days - 1)).strftime("%Y-%m-%d")
                print(f"[日期推算] 由 start_date+travel_days 推出 end_date={normalized['end_date']}")

            elif effective_end and effective_days > 0 and not effective_start:
                e = datetime.strptime(effective_end, "%Y-%m-%d")
                normalized["start_date"] = (e - timedelta(days=effective_days - 1)).strftime("%Y-%m-%d")
                print(f"[日期推算] 由 end_date+travel_days 推出 start_date={normalized['start_date']}")

            elif effective_start and effective_end and not effective_days:
                s = datetime.strptime(effective_start, "%Y-%m-%d")
                e = datetime.strptime(effective_end, "%Y-%m-%d")
                normalized["travel_days"] = (e - s).days + 1
                print(f"[日期推算] 由 start_date+end_date 推出 travel_days={normalized['travel_days']}")
        except Exception as e:
            print(f"[日期推算失败] {e}")

    async def _generate_response(self, message: str, context: Dict, history: List[Dict]) -> str:
        """调用 LLM 生成回复"""
        dates = self._build_date_context()
        context_str = self._format_context(context)
        missing = self._get_missing_fields(context)
        missing_str = ", ".join(missing) if missing else "无（信息已完整，可以开始规划）"

        system_prompt = DIALOGUE_SYSTEM_PROMPT.format(
            today=dates["today"],
            tomorrow=dates["tomorrow"],
            current_year=dates["current_year"],
            context_str=context_str,
            missing_str=missing_str
        )

        messages = [SystemMessage(content=system_prompt)]
        for h in history[-6:]:
            if h["role"] == "user":
                messages.append(HumanMessage(content=h["content"]))
            elif h["role"] == "assistant":
                messages.append(AIMessage(content=h["content"]))
        messages.append(HumanMessage(content=message))

        result = await self.llm.ainvoke(messages)
        return result.content

    def _parse_response(self, response: str) -> Dict[str, Any]:
        """解析 LLM 回复，提取 JSON 中的 intent、reply、action"""
        try:
            parsed = self._extract_json(response)
            return {
                "intent": parsed.get("intent", "chat"),
                "extracted": {},  # 由 _extract_info_with_llm 提供，此处占位
                "reply": parsed.get("reply", self._clean_json_from_text(response)),
                "action": parsed.get("action", "none"),
            }
        except Exception:
            pass

        # JSON 提取失败，从文本中找内联 JSON
        try:
            json_match = re.search(r'\{[\s\S]*?"intent"[\s\S]*?"reply"[\s\S]*?\}', response)
            if json_match:
                parsed = json.loads(json_match.group())
                return {
                    "intent": parsed.get("intent", "chat"),
                    "extracted": {},
                    "reply": parsed.get("reply", self._clean_json_from_text(response)),
                    "action": parsed.get("action", "none"),
                }
        except Exception:
            pass

        # 完全失败，返回纯文本
        return {
            "intent": "chat",
            "extracted": {},
            "reply": self._clean_json_from_text(response) or response,
            "action": "none",
        }

    def _clean_json_from_text(self, text: str) -> str:
        """从回复中移除 JSON 代码块，保留纯文本"""
        text = re.sub(r'```json[\s\S]*?```', '', text)
        text = re.sub(r'\{[\s\S]*?"reply"[\s\S]*?\}', '', text)
        text = re.sub(r'\n{3,}', '\n\n', text.strip())
        return text.strip()

    def _extract_json(self, text: str) -> Dict:
        """从文本中提取 JSON（支持代码块和内联）"""
        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            json_str = text[start:end].strip()
        elif "```" in text:
            start = text.find("```") + 3
            end = text.find("```", start)
            json_str = text[start:end].strip()
        elif "{" in text and "}" in text:
            start = text.find("{")
            end = text.rfind("}") + 1
            json_str = text[start:end]
        else:
            raise ValueError("未找到 JSON")
        return json.loads(json_str)


    def _update_context(self, store: MemoryStore, session_id: str, current: Dict, extracted: Dict) -> Dict:
        """根据提取的信息更新旅行上下文"""
        updates = {}

        for field in ["city", "start_date", "end_date", "travel_days", "transportation", "accommodation"]:
            value = extracted.get(field)
            if value and value != current.get(field):
                updates[field] = value

        # free_text 按条目合并去重
        new_free_text = extracted.get("free_text", "")
        if new_free_text:
            merged = self._merge_free_text(current.get("free_text", ""), new_free_text)
            if merged != current.get("free_text", ""):
                updates["free_text"] = merged

        # preferences 合并去重
        new_prefs = extracted.get("preferences", [])
        if new_prefs:
            existing_prefs = current.get("preferences", [])
            if isinstance(new_prefs, str):
                new_prefs = [p.strip() for p in new_prefs.split(",") if p.strip()]
            merged = list(set(existing_prefs + new_prefs))
            if merged != existing_prefs:
                updates["preferences"] = merged

        # 自动计算天数
        if "start_date" in updates and "end_date" in updates:
            try:
                start = datetime.strptime(updates["start_date"], "%Y-%m-%d")
                end = datetime.strptime(updates["end_date"], "%Y-%m-%d")
                updates["travel_days"] = (end - start).days + 1
            except:
                pass

        if updates:
            store.update_trip_context(session_id, **updates)

        updated = store.get_trip_info(session_id)
        missing = self._get_missing_fields(updated)
        if not missing and updated.get("status") == "collecting":
            store.update_trip_context(session_id, status="ready")

        return updated

    def _merge_free_text(self, existing: str, new: str) -> str:
        """合并 free_text，按条目去重避免重复

        Args:
            existing: 已有的 free_text，如 "想去南极洛"
            new: 新提取的 free_text，如 "想去南极洛；徒步"

        Returns:
            合并后的 free_text，如 "想去南极洛；徒步"
        """
        if not new:
            return existing
        if not existing:
            return new

        # 分割成条目列表
        existing_items = [item.strip() for item in existing.split("；") if item.strip()]
        new_items = [item.strip() for item in new.split("；") if item.strip()]

        # 只添加不存在的条目（条目级去重）
        for item in new_items:
            if item not in existing_items:
                existing_items.append(item)

        merged = "；".join(existing_items)
        return merged[:197] + "..." if len(merged) > 200 else merged

    def _get_missing_fields(self, context: Dict) -> List[str]:
        """获取缺失的必填字段"""
        required = {
            "city": "目的地城市",
            "start_date": "开始日期",
            "end_date": "结束日期",
            "travel_days": "旅行天数",
            "transportation": "交通方式",
            "accommodation": "住宿偏好",
        }
        missing = [name for field, name in required.items() if not context.get(field)]
        prefs = context.get("preferences") or []
        if not (isinstance(prefs, list) and len(prefs) > 0):
            missing.append("旅行偏好")
        return missing

    def _format_context(self, context: Dict) -> str:
        """格式化上下文信息"""
        lines = []
        for field, name in [
            ("city", "目的地"), ("start_date", "开始日期"), ("end_date", "结束日期"),
            ("travel_days", "天数"), ("transportation", "交通方式"),
            ("accommodation", "住宿偏好"), ("preferences", "旅行偏好"), ("free_text", "额外要求"),
        ]:
            value = context.get(field)
            if field == "preferences" and value:
                value = ", ".join(value)
            lines.append(f"  {name}: {value if value else '未提供'}")
        return "\n".join(lines)


# 全局实例
_dialogue_agent = None


def get_dialogue_agent() -> DialogueAgent:
    """获取 DialogueAgent 实例（单例）"""
    global _dialogue_agent
    if _dialogue_agent is None:
        _dialogue_agent = DialogueAgent()
    return _dialogue_agent
