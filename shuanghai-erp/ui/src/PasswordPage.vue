<script setup lang="ts">
import { ElButton } from 'element-plus'
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { errorText } from './api'
import { useAuthStore } from './authStore'
import { destination } from './router'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const currentPassword = ref('')
const newPassword = ref('')
const confirmation = ref('')
const busy = ref(false)
const error = ref('')

async function save() {
  if (busy.value) return
  if (newPassword.value !== confirmation.value) { error.value = '两次输入的新密码不同。'; return }
  busy.value = true
  error.value = ''
  try {
    await auth.changePassword(currentPassword.value, newPassword.value)
    await router.replace({ path: '/login', query: { changed: '1', next: destination(route.query.next) } })
  } catch (err) {
    error.value = errorText(err)
  } finally {
    currentPassword.value = ''
    newPassword.value = ''
    confirmation.value = ''
    busy.value = false
  }
}

async function exit() {
  try {
    await auth.logout()
    await router.replace('/login')
  } catch (err) { error.value = errorText(err) }
}
</script>

<template>
  <section class="auth-card password-card" aria-labelledby="password-heading">
    <h1 id="password-heading">修改密码</h1>
    <p v-if="auth.account?.mustChangePassword">请先修改初始密码，再登录办理业务。</p>
    <form class="auth-form" @submit.prevent="save">
      <input type="text" name="username" autocomplete="username" :value="auth.account?.username" hidden readonly />
      <label>当前密码<input v-model="currentPassword" type="password" autocomplete="current-password" maxlength="256" required /></label>
      <label>新密码<input v-model="newPassword" type="password" autocomplete="new-password" minlength="15" maxlength="256" aria-describedby="password-hint" required /></label>
      <small id="password-hint">使用 15–128 个字符。</small>
      <label>确认新密码<input v-model="confirmation" type="password" autocomplete="new-password" maxlength="256" required /></label>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <ElButton type="primary" native-type="submit" :loading="busy">保存新密码</ElButton>
      <ElButton v-if="auth.account?.mustChangePassword" :disabled="busy" @click="exit">退出登录</ElButton>
    </form>
  </section>
</template>
