<template>
  <div class="home-container">
    <!-- 背景装饰 -->
    <div class="bg-decoration">
      <div class="circle circle-1"></div>
      <div class="circle circle-2"></div>
      <div class="circle circle-3"></div>
    </div>

    <!-- 页面标题 -->
    <div class="page-header">
      <div class="icon-wrapper">
        <span class="icon">✈️</span>
      </div>
      <h1 class="page-title">智能旅行助手</h1>
      <p class="page-subtitle">和我聊聊天，告诉我你的旅行想法，我来帮你规划完美行程 ✨</p>
    </div>

    <!-- 主内容区域：左侧聊天 + 右侧表单 -->
    <a-row :gutter="24" class="main-content">
      <!-- 左侧：聊天面板 -->
      <a-col :span="14">
        <a-card class="chat-card" :bordered="false">
          <div class="chat-header">
            <span class="chat-icon">💬</span>
            <span class="chat-title">旅行助手小旅</span>
            <a-space>
              <a-tag v-if="sessionId" color="blue" class="session-tag">会话中</a-tag>
              <a-button
                v-if="sessionId && messages.length > 1"
                type="text"
                danger
                size="small"
                @click="clearChat"
              >
                🗑️ 清空对话
              </a-button>
            </a-space>
          </div>

          <!-- 消息列表 -->
          <div class="message-list" ref="messageListRef">
            <div
              v-for="(msg, index) in messages"
              :key="index"
              :class="['message-item', msg.role === 'user' ? 'message-user' : 'message-assistant']"
            >
              <div class="message-avatar">
                <span v-if="msg.role === 'user'">👤</span>
                <span v-else>🤖</span>
              </div>
              <div class="message-bubble">
                <div class="message-content">{{ msg.content }}</div>
                <div v-if="msg.type === 'question'" class="message-hint">💡 请回答以上问题，帮助我更好地为你规划</div>
              </div>
            </div>

            <!-- 加载状态 -->
            <div v-if="chatLoading" class="message-item message-assistant">
              <div class="message-avatar"><span>🤖</span></div>
              <div class="message-bubble loading-bubble">
                <a-spin size="small" />
                <span class="loading-text">小旅正在思考...</span>
              </div>
            </div>
          </div>

          <!-- 输入区域 -->
          <div class="chat-input-area">
            <a-input
              v-model:value="inputMessage"
              placeholder="告诉我你想去哪里玩..."
              size="large"
              class="chat-input"
              @keydown.enter.prevent="sendMessage"
              :disabled="chatLoading"
              ref="inputRef"
            >
              <template #suffix>
                <a-button
                  type="primary"
                  shape="circle"
                  size="large"
                  @click="sendMessage"
                  :loading="chatLoading"
                  class="send-button"
                >
                  <span v-if="!chatLoading">📤</span>
                </a-button>
              </template>
            </a-input>
          </div>
        </a-card>
      </a-col>

      <!-- 右侧：表单面板 -->
      <a-col :span="10">
        <a-card class="form-card" :bordered="false">
          <div class="form-header">
            <span class="form-icon">📝</span>
            <span class="form-title">旅行信息</span>
            <a-tag
              :color="isInfoComplete ? 'success' : 'warning'"
              class="status-tag"
            >
              {{ isInfoComplete ? '✅ 信息完整' : '⏳ 收集中' }}
            </a-tag>
          </div>

          <!-- 旅行信息表单 -->
          <a-form layout="vertical" class="trip-form">
            <!-- 目的地 -->
            <a-form-item label="目的地城市">
              <a-input
                v-model:value="tripInfo.city"
                placeholder="例如: 北京"
                size="middle"
                @change="updateTripInfo('city', tripInfo.city)"
              >
                <template #prefix>🏙️</template>
              </a-input>
            </a-form-item>

            <!-- 日期 -->
            <a-row :gutter="12">
              <a-col :span="12">
                <a-form-item label="开始日期">
                  <a-date-picker
                    v-model:value="startDateValue"
                    style="width: 100%"
                    placeholder="选择日期"
                    @change="handleDateChange"
                  />
                </a-form-item>
              </a-col>
              <a-col :span="12">
                <a-form-item label="结束日期">
                  <a-date-picker
                    v-model:value="endDateValue"
                    style="width: 100%"
                    placeholder="选择日期"
                    @change="handleDateChange"
                  />
                </a-form-item>
              </a-col>
            </a-row>

            <!-- 天数 -->
            <a-form-item label="旅行天数">
              <div class="days-display">
                <span class="days-value">{{ tripInfo.travel_days || 0 }}</span>
                <span class="days-unit">天</span>
              </div>
            </a-form-item>

            <!-- 交通和住宿 -->
            <a-row :gutter="12">
              <a-col :span="12">
                <a-form-item label="交通方式">
                  <a-select v-model:value="tripInfo.transportation" @change="updateTripInfo('transportation', tripInfo.transportation)">
                    <a-select-option value="公共交通">🚇 公共交通</a-select-option>
                    <a-select-option value="自驾">🚗 自驾</a-select-option>
                    <a-select-option value="步行">🚶 步行</a-select-option>
                    <a-select-option value="混合">🔀 混合</a-select-option>
                  </a-select>
                </a-form-item>
              </a-col>
              <a-col :span="12">
                <a-form-item label="住宿偏好">
                  <a-select v-model:value="tripInfo.accommodation" @change="updateTripInfo('accommodation', tripInfo.accommodation)">
                    <a-select-option value="经济型酒店">💰 经济型</a-select-option>
                    <a-select-option value="舒适型酒店">🏨 舒适型</a-select-option>
                    <a-select-option value="豪华酒店">⭐ 豪华型</a-select-option>
                    <a-select-option value="民宿">🏡 民宿</a-select-option>
                  </a-select>
                </a-form-item>
              </a-col>
            </a-row>

            <!-- 偏好标签 -->
            <a-form-item label="旅行偏好">
              <div class="preference-tags">
                <a-checkable-tag
                  v-for="tag in preferenceOptions"
                  :key="tag"
                  :checked="isPreferenceChecked(tag)"
                  @change="(checked: boolean) => togglePreference(tag, checked)"
                  class="pref-tag"
                >
                  {{ tag }}
                </a-checkable-tag>
              </div>
            </a-form-item>

            <!-- 额外要求 -->
            <a-form-item label="额外要求">
              <a-textarea
                v-model:value="tripInfo.free_text"
                placeholder="特殊需求..."
                :rows="2"
                @change="updateTripInfo('free_text', tripInfo.free_text)"
              />
            </a-form-item>
          </a-form>

          <!-- 生成计划按钮 -->
          <a-button
            type="primary"
            size="large"
            block
            class="generate-button"
            :loading="planLoading"
            :disabled="!isInfoComplete"
            @click="generatePlan"
          >
            <span v-if="!planLoading">
              <span class="button-icon">🚀</span>
              <span>{{ isInfoComplete ? '开始规划我的旅行' : '信息不完整，请先填写' }}</span>
            </span>
            <span v-else>正在生成计划中...</span>
          </a-button>

          <!-- 进度显示 -->
          <div v-if="planLoading" class="plan-progress">
            <a-progress
              :percent="planProgress"
              status="active"
              :stroke-color="{ '0%': '#667eea', '100%': '#764ba2' }"
            />
            <p class="progress-text">{{ planStatus }}</p>
          </div>
        </a-card>
      </a-col>
    </a-row>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, nextTick, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { message } from 'ant-design-vue'
import dayjs from 'dayjs'
import type { Dayjs } from 'dayjs'
import {
  sendChatMessage,
  generatePlanFromChat,
  getChatHistory,
  getTripContext,
  clearChatMessages
} from '@/services/api'
import type { ChatMessage, TripInfo } from '@/types'

const router = useRouter()
const route = useRoute()

// ========== 状态 ==========
const sessionId = ref<string>('')
const messages = ref<ChatMessage[]>([
  {
    role: 'assistant',
    content: '你好呀！我是你的旅行助手小旅 ✈️\n\n想去哪里玩呢？告诉我你的目的地、日期和偏好，我来帮你规划一次完美的旅行！\n\n比如你可以说："我想去北京玩3天，喜欢历史文化和美食"',
    type: 'chat'
  }
])
const inputMessage = ref('')
const chatLoading = ref(false)
const planLoading = ref(false)
const planProgress = ref(0)
const planStatus = ref('')
const messageListRef = ref<HTMLElement>()
const inputRef = ref<any>()

const preferenceOptions = ['🏛️ 历史文化', '🏞️ 自然风光', '🍜 美食', '🛍️ 购物', '🎨 艺术', '☕ 休闲', '📸 拍照', '🏔️ 户外']

// 旅行信息（与后端同步）
const tripInfo = reactive<TripInfo>({
  city: '',
  start_date: '',
  end_date: '',
  travel_days: 0,
  transportation: '公共交通',
  accommodation: '经济型酒店',
  preferences: [],
  free_text: '',
  status: 'collecting'
})

// 日期选择器绑定值
const startDateValue = ref<Dayjs | null>(null)
const endDateValue = ref<Dayjs | null>(null)

// 信息是否完整
const isInfoComplete = computed(() => {
  return !!(
    tripInfo.city &&
    tripInfo.start_date &&
    tripInfo.end_date &&
    tripInfo.travel_days > 0
  )
})

// ========== 方法 ==========

const scrollToBottom = () => {
  nextTick(() => {
    const el = messageListRef.value
    if (el) {
      el.scrollTop = el.scrollHeight
    }
  })
}

const sendMessage = async () => {
  const text = inputMessage.value.trim()
  if (!text || chatLoading.value) return

  // 添加用户消息
  messages.value.push({
    role: 'user',
    content: text,
    type: 'chat'
  })
  chatLoading.value = true
  scrollToBottom()

  // 延迟清空输入框，避免与 keydown 事件竞争
  setTimeout(() => {
    inputMessage.value = ''
    // 自动聚焦回输入框
    nextTick(() => {
      inputRef.value?.focus()
    })
  }, 50)

  try {
    const response = await sendChatMessage({
      session_id: sessionId.value || undefined,
      message: text
    })

    if (response.success) {
      // 保存 sessionId
      if (!sessionId.value) {
        sessionId.value = response.session_id
      }

      // 添加助手回复
      messages.value.push({
        role: 'assistant',
        content: response.reply,
        type: response.is_complete ? 'chat' : 'question'
      })

      // 同步旅行信息到表单
      if (response.trip_info) {
        syncTripInfo(response.trip_info)
      }
    }
  } catch (error: any) {
    message.error(error.message || '发送失败')
    messages.value.push({
      role: 'assistant',
      content: '抱歉，我好像出了点问题，请稍后再试 🙏',
      type: 'error'
    })
  } finally {
    chatLoading.value = false
    scrollToBottom()
  }
}

const syncTripInfo = (info: TripInfo) => {
  // 使用显式判断，确保非空值能正确更新（空字符串不覆盖已有值）
  if (info.city !== undefined && info.city !== null && info.city !== '') {
    tripInfo.city = info.city
  }
  if (info.start_date !== undefined && info.start_date !== null && info.start_date !== '') {
    tripInfo.start_date = info.start_date
  }
  if (info.end_date !== undefined && info.end_date !== null && info.end_date !== '') {
    tripInfo.end_date = info.end_date
  }
  if (info.travel_days !== undefined && info.travel_days !== null && info.travel_days > 0) {
    tripInfo.travel_days = info.travel_days
  }
  if (info.transportation !== undefined && info.transportation !== null && info.transportation !== '') {
    tripInfo.transportation = info.transportation
  }
  if (info.accommodation !== undefined && info.accommodation !== null && info.accommodation !== '') {
    tripInfo.accommodation = info.accommodation
  }
  if (info.preferences !== undefined && info.preferences !== null && Array.isArray(info.preferences)) {
    tripInfo.preferences = info.preferences
  }
  if (info.free_text !== undefined && info.free_text !== null) {
    tripInfo.free_text = info.free_text
  }
  if (info.status !== undefined && info.status !== null && info.status !== '') {
    tripInfo.status = info.status
  }

  // 同步日期选择器
  if (tripInfo.start_date) {
    startDateValue.value = dayjs(tripInfo.start_date)
  }
  if (tripInfo.end_date) {
    endDateValue.value = dayjs(tripInfo.end_date)
  }
}

const handleDateChange = () => {
  if (startDateValue.value) {
    tripInfo.start_date = startDateValue.value.format('YYYY-MM-DD')
  }
  if (endDateValue.value) {
    tripInfo.end_date = endDateValue.value.format('YYYY-MM-DD')
  }
  if (startDateValue.value && endDateValue.value) {
    const days = endDateValue.value.diff(startDateValue.value, 'day') + 1
    if (days > 0) {
      tripInfo.travel_days = days
    }
  }
}

// 去除偏好标签前的 emoji 和空格，只保留中文部分
const cleanPrefTag = (tag: string): string => {
  if (!tag) return ''
  // 匹配第一个中文字符，从那里截取
  const match = tag.match(/[一-鿿]/)
  return match && match.index !== undefined ? tag.slice(match.index) : tag
}

// 判断某个偏好标签是否已被选中
const isPreferenceChecked = (tag: string): boolean => {
  const clean = cleanPrefTag(tag)
  const prefs = tripInfo.preferences || []
  return prefs.some(p => p === tag || cleanPrefTag(p) === clean)
}

const togglePreference = (tag: string, checked: boolean) => {
  const cleanTag = cleanPrefTag(tag)
  const current = tripInfo.preferences || []
  if (checked) {
    if (!current.some(p => cleanPrefTag(p) === cleanTag)) {
      tripInfo.preferences = [...current, cleanTag]
    }
  } else {
    tripInfo.preferences = current.filter(p => cleanPrefTag(p) !== cleanTag)
  }
}

const updateTripInfo = (_field: string, _value: any) => {
  // 表单手动修改时，直接更新本地状态
  // 下次对话时会同步到后端
}

const clearChat = async () => {
  if (!sessionId.value) return
  try {
    await clearChatMessages(sessionId.value)
    messages.value = [{
      role: 'assistant',
      content: '对话已清空。让我们重新开始吧！想去哪里玩呢？',
      type: 'chat'
    }]
    message.success('对话已清空')
  } catch (error: any) {
    message.error(error.message || '清空失败')
  }
}

const generatePlan = async () => {
  if (!isInfoComplete.value) {
    message.warning('请填写完整信息')
    return
  }

  planLoading.value = true
  planProgress.value = 0
  planStatus.value = '正在初始化...'

  // 模拟进度
  const interval = setInterval(() => {
    if (planProgress.value < 90) {
      planProgress.value += Math.random() * 15
      if (planProgress.value > 30) planStatus.value = '🔍 搜索景点中...'
      if (planProgress.value > 50) planStatus.value = '🌤️ 查询天气中...'
      if (planProgress.value > 70) planStatus.value = '🏨 推荐酒店中...'
      if (planProgress.value > 85) planStatus.value = '📋 生成行程中...'
    }
  }, 600)

  try {
    // 如果没有 session，先创建一个（通过发送一条系统消息）
    if (!sessionId.value) {
      const initResponse = await sendChatMessage({
        message: `我要规划去${tripInfo.city}的旅行，从${tripInfo.start_date}到${tripInfo.end_date}，共${tripInfo.travel_days}天。交通方式：${tripInfo.transportation}，住宿：${tripInfo.accommodation}。偏好：${tripInfo.preferences.join('、')}。${tripInfo.free_text ? '额外要求：' + tripInfo.free_text : ''}`
      })
      if (initResponse.success && initResponse.session_id) {
        sessionId.value = initResponse.session_id
        // 同步后端提取的信息到表单
        if (initResponse.trip_info) {
          syncTripInfo(initResponse.trip_info)
        }
      } else {
        clearInterval(interval)
        planLoading.value = false
        message.error('创建会话失败，请重试')
        return
      }
    }

    // 再次检查 sessionId 是否有效
    if (!sessionId.value) {
      clearInterval(interval)
      planLoading.value = false
      message.error('会话创建失败，请刷新页面重试')
      return
    }

    // 再次检查信息是否完整（同步后可能不完整）
    if (!isInfoComplete.value) {
      message.warning('旅行信息不完整，请先和小旅聊聊补充完整')
      clearInterval(interval)
      planLoading.value = false
      return
    }

    const response = await generatePlanFromChat(sessionId.value)
    clearInterval(interval)
    planProgress.value = 100
    planStatus.value = '✅ 完成!'

    if (response.success && response.data) {
      sessionStorage.setItem('tripPlan', JSON.stringify(response.data))
      sessionStorage.setItem('sessionId', sessionId.value)
      message.success('旅行计划生成成功!')
      setTimeout(() => {
        router.push('/result')
      }, 500)
    } else {
      message.error(response.message || '生成失败')
    }
  } catch (error: any) {
    clearInterval(interval)
    message.error(error.message || '生成失败')
  } finally {
    setTimeout(() => {
      planLoading.value = false
    }, 800)
  }
}

// ========== 页面加载时检查 URL 参数，加载已有会话 ==========
onMounted(async () => {
  const querySessionId = route.query.session_id as string
  const mode = route.query.mode as string

  if (querySessionId) {
    sessionId.value = querySessionId
    console.log('[Home] 加载已有会话:', querySessionId, '模式:', mode)

    try {
      // 加载对话历史
      const history = await getChatHistory(querySessionId)
      if (history.success && history.messages.length > 0) {
        messages.value = history.messages.map(m => ({
          role: m.role as 'user' | 'assistant',
          content: m.content,
          type: m.type
        }))
      }

      // 加载旅行上下文
      const context = await getTripContext(querySessionId)
      if (context.success && context.trip_info) {
        syncTripInfo(context.trip_info)
      }

      // 如果是修改模式，添加提示消息
      if (mode === 'modify') {
        messages.value.push({
          role: 'assistant',
          content: '欢迎回来！我已经加载了你之前的旅行计划。你想怎么修改呢？\n\n比如：\n• "把故宫换成颐和园"\n• "第二天天气不好，改室内活动"\n• "预算太高了，找便宜点的酒店"',
          type: 'chat'
        })
        scrollToBottom()
      }
    } catch (e) {
      console.error('加载会话失败:', e)
    }
  }
})
</script>

<style scoped>
.home-container {
  min-height: 100vh;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  padding: 40px 20px;
  position: relative;
  overflow: hidden;
}

/* 背景装饰 */
.bg-decoration {
  position: absolute;
  top: 0; left: 0;
  width: 100%; height: 100%;
  pointer-events: none;
  overflow: hidden;
}

.circle {
  position: absolute;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.08);
  animation: float 20s infinite ease-in-out;
}

.circle-1 { width: 300px; height: 300px; top: -100px; left: -100px; }
.circle-2 { width: 200px; height: 200px; top: 50%; right: -50px; animation-delay: 5s; }
.circle-3 { width: 150px; height: 150px; bottom: -50px; left: 30%; animation-delay: 10s; }

@keyframes float {
  0%, 100% { transform: translateY(0) rotate(0deg); }
  50% { transform: translateY(-30px) rotate(180deg); }
}

/* 页面标题 */
.page-header {
  text-align: center;
  margin-bottom: 30px;
  position: relative;
  z-index: 1;
}

.icon-wrapper { margin-bottom: 12px; }
.icon { font-size: 60px; display: inline-block; animation: bounce 2s infinite; }

@keyframes bounce {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-15px); }
}

.page-title {
  font-size: 42px;
  font-weight: 800;
  color: #ffffff;
  margin-bottom: 10px;
  text-shadow: 2px 2px 4px rgba(0,0,0,0.3);
}

.page-subtitle {
  font-size: 16px;
  color: rgba(255,255,255,0.9);
  margin: 0;
}

/* 主内容 */
.main-content {
  max-width: 1400px;
  margin: 0 auto;
  position: relative;
  z-index: 1;
}

/* 聊天卡片 */
.chat-card {
  border-radius: 20px;
  box-shadow: 0 20px 60px rgba(0,0,0,0.3);
  background: rgba(255,255,255,0.98) !important;
  height: calc(100vh - 220px);
  display: flex;
  flex-direction: column;
}

/* Ant Card Body 也需要 flex 布局 */
.chat-card :deep(.ant-card-body) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: 0 !important;
}

.chat-header {
  display: flex;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 2px solid #f0f0f0;
}

.chat-icon { font-size: 24px; margin-right: 10px; }
.chat-title { font-size: 18px; font-weight: 600; flex: 1; }
.session-tag { font-size: 12px; }

/* 消息列表 - 关键：min-height: 0 让 flex 子元素可以缩小并滚动 */
.message-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  scroll-behavior: smooth;
}

/* 自定义滚动条样式 */
.message-list::-webkit-scrollbar {
  width: 6px;
}

.message-list::-webkit-scrollbar-track {
  background: transparent;
}

.message-list::-webkit-scrollbar-thumb {
  background: rgba(102, 126, 234, 0.3);
  border-radius: 3px;
}

.message-list::-webkit-scrollbar-thumb:hover {
  background: rgba(102, 126, 234, 0.6);
}

.message-item {
  display: flex;
  gap: 10px;
  align-items: flex-start;
}

.message-user { flex-direction: row-reverse; }

.message-avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: linear-gradient(135deg, #667eea, #764ba2);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  flex-shrink: 0;
}

.message-bubble {
  max-width: 75%;
  padding: 12px 16px;
  border-radius: 16px;
  font-size: 14px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.message-assistant .message-bubble {
  background: #f5f7ff;
  border-bottom-left-radius: 4px;
  color: #333;
}

.message-user .message-bubble {
  background: linear-gradient(135deg, #667eea, #764ba2);
  color: white;
  border-bottom-right-radius: 4px;
}

.message-hint {
  margin-top: 8px;
  font-size: 12px;
  color: #667eea;
  opacity: 0.8;
}

.loading-bubble {
  display: flex;
  align-items: center;
  gap: 10px;
  background: #f5f7ff;
}

.loading-text { color: #667eea; font-size: 13px; }

/* 输入区域 */
.chat-input-area {
  padding: 16px 20px;
  border-top: 1px solid #f0f0f0;
}

.chat-input :deep(.ant-input) {
  border-radius: 24px;
  padding: 12px 20px;
  font-size: 14px;
  border: 2px solid #e8e8e8;
}

.chat-input :deep(.ant-input:focus) {
  border-color: #667eea;
  box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
}

.send-button {
  background: linear-gradient(135deg, #667eea, #764ba2) !important;
  border: none !important;
  width: 44px;
  height: 44px;
}

/* 表单卡片 */
.form-card {
  border-radius: 20px;
  box-shadow: 0 20px 60px rgba(0,0,0,0.3);
  background: rgba(255,255,255,0.98) !important;
  height: calc(100vh - 220px);
  overflow-y: auto;
}

.form-header {
  display: flex;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 2px solid #f0f0f0;
  margin-bottom: 16px;
}

.form-icon { font-size: 20px; margin-right: 10px; }
.form-title { font-size: 16px; font-weight: 600; flex: 1; }
.status-tag { font-size: 12px; }

/* 表单 */
.trip-form { padding: 0 8px; }

.trip-form :deep(.ant-form-item) {
  margin-bottom: 12px;
}

.trip-form :deep(.ant-form-item-label) {
  font-size: 13px;
  font-weight: 500;
  padding-bottom: 4px;
}

/* 天数显示 */
.days-display {
  display: inline-flex;
  align-items: center;
  padding: 6px 16px;
  background: linear-gradient(135deg, #667eea, #764ba2);
  border-radius: 20px;
  color: white;
}

.days-value { font-size: 20px; font-weight: 700; margin-right: 4px; }
.days-unit { font-size: 12px; }

/* 偏好标签 */
.preference-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.pref-tag {
  padding: 4px 12px;
  border-radius: 16px;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
}

.pref-tag:hover {
  opacity: 0.8;
}

/* 生成按钮 */
.generate-button {
  margin-top: 16px;
  height: 48px;
  border-radius: 24px;
  font-size: 16px;
  font-weight: 600;
  background: linear-gradient(135deg, #667eea, #764ba2);
  border: none;
}

.generate-button:disabled {
  background: #d9d9d9;
  color: #999;
}

.button-icon { margin-right: 6px; }

/* 进度条 */
.plan-progress {
  margin-top: 16px;
  padding: 12px;
  background: #f5f7ff;
  border-radius: 12px;
}

.progress-text {
  text-align: center;
  margin-top: 8px;
  color: #667eea;
  font-size: 13px;
}
</style>
