<template>
  <div id="app">
    <a-layout style="min-height: 100vh">
      <!-- 顶部导航 -->
      <a-layout-header class="app-header">
        <div class="header-content">
          <div class="logo" @click="$router.push('/')">
            <span class="logo-icon">✈️</span>
            <span class="logo-text">智能旅行助手</span>
          </div>

          <a-menu
            mode="horizontal"
            theme="dark"
            :selected-keys="[currentRoute]"
            class="nav-menu"
            @click="handleMenuClick"
          >
            <a-menu-item key="/">
              <span>💬 对话规划</span>
            </a-menu-item>
            <a-menu-item key="/history">
              <span>📚 历史记录</span>
            </a-menu-item>
          </a-menu>
        </div>
      </a-layout-header>

      <!-- 主内容区 -->
      <a-layout-content class="app-content">
        <router-view />
      </a-layout-content>

      <!-- 底部 -->
      <a-layout-footer class="app-footer">
        <div class="footer-content">
          <span>智能旅行助手 ©2025 | LangGraph + LangChain</span>
        </div>
      </a-layout-footer>
    </a-layout>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()
const currentRoute = ref(route.path)

watch(() => route.path, (newPath) => {
  currentRoute.value = newPath
})

const handleMenuClick = ({ key }: { key: string }) => {
  router.push(key)
}
</script>

<style>
#app {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial,
    'Noto Sans', sans-serif;
}

.app-header {
  background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%) !important;
  padding: 0 40px;
  height: 64px;
  line-height: 64px;
  position: sticky;
  top: 0;
  z-index: 100;
  box-shadow: 0 2px 12px rgba(0,0,0,0.3);
}

.header-content {
  max-width: 1400px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.logo {
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
  user-select: none;
  transition: opacity 0.3s;
}

.logo:hover {
  opacity: 0.8;
}

.logo-icon {
  font-size: 28px;
}

.logo-text {
  font-size: 20px;
  font-weight: 700;
  color: #fff;
  background: linear-gradient(135deg, #667eea, #a855f7);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.nav-menu {
  background: transparent !important;
  border-bottom: none;
  font-size: 15px;
}

.nav-menu :deep(.ant-menu-item) {
  color: rgba(255,255,255,0.7);
  transition: all 0.3s;
}

.nav-menu :deep(.ant-menu-item:hover) {
  color: #fff;
}

.nav-menu :deep(.ant-menu-item-selected) {
  color: #fff !important;
  background: rgba(102, 126, 234, 0.3) !important;
  border-radius: 8px;
}

.app-content {
  min-height: calc(100vh - 128px);
}

.app-footer {
  background: #1a1a2e;
  text-align: center;
  padding: 16px;
  color: rgba(255,255,255,0.5);
  font-size: 13px;
}

.footer-content {
  max-width: 1400px;
  margin: 0 auto;
}
</style>
