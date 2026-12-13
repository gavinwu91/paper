<script setup lang="ts">
import { ElAside, ElButton, ElConfigProvider, ElContainer, ElMain, ElMenu, ElMenuItem, ElMenuItemGroup } from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import { onMounted, onUnmounted, ref } from 'vue'
import { RouterLink, RouterView, useRoute, useRouter } from 'vue-router'
import { errorText } from './api'
import { useAuthStore } from './authStore'
import { navigation } from './router'

const currentRoute = useRoute()
const router = useRouter()
const auth = useAuthStore()
const signingOut = ref(false)
const logoutError = ref('')

function sessionEnded() {
  auth.forget()
  if (currentRoute.path !== '/login') void router.replace({ path: '/login', query: { next: currentRoute.path } })
}

async function recheckSession() {
  if (document.visibilityState !== 'visible' || !auth.account || signingOut.value) return
  try {
    await auth.restore(true)
    if (!auth.account) sessionEnded()
  } catch { /* The next business request can surface a temporary service outage. */ }
}

async function signOut() {
  if (signingOut.value) return
  signingOut.value = true
  logoutError.value = ''
  try {
    await auth.logout()
    await router.replace('/login')
  } catch (err) { logoutError.value = errorText(err) }
  finally { signingOut.value = false }
}

onMounted(() => {
  window.addEventListener('erp-session-ended', sessionEnded)
  document.addEventListener('visibilitychange', recheckSession)
})
onUnmounted(() => {
  window.removeEventListener('erp-session-ended', sessionEnded)
  document.removeEventListener('visibilitychange', recheckSession)
})
</script>

<template>
  <ElConfigProvider :locale="zhCn">
    <ElContainer v-if="auth.account && !auth.account.mustChangePassword && currentRoute.path !== '/login'" class="layout">
      <ElAside class="sidebar" width="14rem">
        <div class="brand"><span class="brand-mark" aria-hidden="true">双</span><strong>双海进销存</strong></div>
        <nav class="desktop-nav" aria-label="业务导航">
          <ElMenu router :default-active="currentRoute.path" class="side-menu">
            <ElMenuItemGroup v-for="group in navigation" :key="group.label" :title="group.label">
              <ElMenuItem v-for="page in group.routes" :key="page.path" :index="page.path">{{ page.meta?.title }}</ElMenuItem>
            </ElMenuItemGroup>
            <ElMenuItemGroup v-if="auth.account.administrator" title="系统管理">
              <ElMenuItem index="/accounts">员工账号</ElMenuItem>
            </ElMenuItemGroup>
          </ElMenu>
        </nav>
        <nav class="mobile-nav" aria-label="业务导航">
          <template v-for="group in navigation" :key="group.label">
            <RouterLink v-for="page in group.routes" :key="page.path" :to="page.path">{{ page.meta?.title }}</RouterLink>
          </template>
          <RouterLink v-if="auth.account.administrator" to="/accounts">员工账号</RouterLink>
        </nav>
      </ElAside>
      <ElMain class="main">
        <div class="account-bar">
          <span>{{ auth.account.username }} · {{ auth.account.administrator ? '管理员' : '员工' }}</span>
          <RouterLink to="/password">修改密码</RouterLink>
          <ElButton :loading="signingOut" @click="signOut">退出登录</ElButton>
        </div>
        <p v-if="logoutError" class="error" role="alert">{{ logoutError }}</p>
        <RouterView v-slot="{ Component, route }">
          <component :is="Component" :key="route.path" />
        </RouterView>
      </ElMain>
    </ElContainer>
    <div v-else :class="{ 'auth-screen': currentRoute.path === '/password' }"><RouterView /></div>
  </ElConfigProvider>
</template>
