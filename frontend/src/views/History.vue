<template>
  <div class="history-container">
    <!-- 背景装饰 -->
    <div class="bg-decoration">
      <div class="circle circle-1"></div>
      <div class="circle circle-2"></div>
      <div class="circle circle-3"></div>
    </div>

    <!-- 页面标题 -->
    <div class="page-header">
      <div class="icon-wrapper">
        <span class="icon">📚</span>
      </div>
      <h1 class="page-title">历史记录</h1>
      <p class="page-subtitle">查看你之前规划的所有旅行计划</p>
    </div>

    <!-- 会话列表 -->
    <div class="sessions-wrapper">
      <a-row :gutter="[24, 24]">
        <a-col
          v-for="session in sessions"
          :key="session.session_id"
          :xs="24"
          :sm="12"
          :md="8"
          :lg="6"
        >
          <a-card
            class="session-card"
            :bordered="false"
            hoverable
            @click="viewSession(session.session_id)"
          >
            <div class="session-city">
              <span class="city-icon">📍</span>
              <span class="city-name">{{ session.city || '未命名行程' }}</span>
            </div>

            <div class="session-meta">
              <div class="meta-item">
                <span class="meta-label">天数</span>
                <span class="meta-value">{{ session.travel_days || '-' }} 天</span>
              </div>
              <div class="meta-item">
                <span class="meta-label">状态</span>
                <a-tag :color="getStatusColor(session.status)">
                  {{ getStatusText(session.status) }}
                </a-tag>
              </div>
            </div>

            <div class="session-footer">
              <span class="session-date">{{ formatDate(session.created_at) }}</span>
              <a-button
                type="text"
                danger
                size="small"
                @click.stop="deleteSession(session.session_id)"
              >
                🗑️ 删除
              </a-button>
            </div>
          </a-card>
        </a-col>
      </a-row>

      <!-- 空状态 -->
      <div v-if="sessions.length === 0 && !loading" class="empty-state">
        <div class="empty-icon">📭</div>
        <div class="empty-text">还没有旅行计划</div>
        <div class="empty-subtext">去首页和小旅聊聊，规划你的第一次旅行吧</div>
        <a-button type="primary" size="large" class="go-home-btn" @click="$router.push('/')">
          🚀 开始规划
        </a-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { message, Modal } from 'ant-design-vue'
import { getSessions, deleteSession as apiDeleteSession, getTripContext } from '@/services/api'

interface SessionItem {
  session_id: string
  status: string
  created_at: string
  updated_at: string
  city: string
  travel_days: number
  has_plan: boolean
}

const router = useRouter()
const sessions = ref<SessionItem[]>([])
const loading = ref(false)

onMounted(async () => {
  await loadSessions()
})

const loadSessions = async () => {
  loading.value = true
  try {
    const response = await getSessions()
    if (response.success) {
      sessions.value = response.sessions
    }
  } catch (error: any) {
    message.error(error.message || '获取历史记录失败')
  } finally {
    loading.value = false
  }
}

const viewSession = async (sessionId: string) => {
  try {
    const context = await getTripContext(sessionId)
    if (context.plan) {
      // 有计划，直接看结果
      sessionStorage.setItem('tripPlan', JSON.stringify(context.plan))
      sessionStorage.setItem('sessionId', sessionId)
      router.push('/result')
    } else {
      // 没有计划，回到对话继续
      router.push({ path: '/', query: { session_id: sessionId } })
    }
  } catch (error: any) {
    message.error(error.message || '加载失败')
  }
}

const deleteSession = (sessionId: string) => {
  Modal.confirm({
    title: '确认删除',
    content: '确定要删除这个旅行计划吗？此操作不可撤销。',
    okText: '删除',
    okType: 'danger',
    cancelText: '取消',
    async onOk() {
      try {
        await apiDeleteSession(sessionId)
        message.success('已删除')
        await loadSessions()
      } catch (error: any) {
        message.error(error.message || '删除失败')
      }
    }
  })
}

const getStatusColor = (status: string) => {
  const map: Record<string, string> = {
    active: 'blue',
    planning: 'orange',
    completed: 'green',
    closed: 'default'
  }
  return map[status] || 'default'
}

const getStatusText = (status: string) => {
  const map: Record<string, string> = {
    active: '对话中',
    planning: '规划中',
    completed: '已完成',
    closed: '已关闭'
  }
  return map[status] || status
}

const formatDate = (dateStr: string) => {
  if (!dateStr) return ''
  const date = new Date(dateStr)
  return `${date.getMonth() + 1}月${date.getDate()}日 ${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}
</script>

<style scoped>
.history-container {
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
  margin-bottom: 40px;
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

/* 会话列表 */
.sessions-wrapper {
  max-width: 1400px;
  margin: 0 auto;
  position: relative;
  z-index: 1;
}

.session-card {
  border-radius: 16px;
  box-shadow: 0 8px 24px rgba(0,0,0,0.15);
  background: rgba(255,255,255,0.98) !important;
  cursor: pointer;
  transition: all 0.3s ease;
}

.session-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 16px 40px rgba(0,0,0,0.2);
}

.session-city {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 16px;
}

.city-icon { font-size: 24px; }
.city-name {
  font-size: 20px;
  font-weight: 600;
  color: #333;
}

.session-meta {
  display: flex;
  gap: 16px;
  margin-bottom: 16px;
}

.meta-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.meta-label {
  font-size: 12px;
  color: #999;
}

.meta-value {
  font-size: 14px;
  font-weight: 500;
  color: #333;
}

.session-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 12px;
  border-top: 1px solid #f0f0f0;
}

.session-date {
  font-size: 12px;
  color: #999;
}

/* 空状态 */
.empty-state {
  text-align: center;
  padding: 80px 20px;
  position: relative;
  z-index: 1;
}

.empty-icon { font-size: 80px; margin-bottom: 20px; }
.empty-text {
  font-size: 24px;
  font-weight: 600;
  color: white;
  margin-bottom: 12px;
}
.empty-subtext {
  font-size: 16px;
  color: rgba(255,255,255,0.8);
  margin-bottom: 32px;
}
.go-home-btn {
  height: 48px;
  border-radius: 24px;
  font-size: 16px;
  font-weight: 600;
  background: linear-gradient(135deg, #ff6b6b, #feca57);
  border: none;
}
</style>
