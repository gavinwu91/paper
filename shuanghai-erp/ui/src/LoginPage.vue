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
const username = ref('')
const password = ref('')
const busy = ref(false)
const error = ref('')

async function signIn() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await auth.login(username.value, password.value)
    const next = destination(route.query.next)
    await router.replace(auth.account?.mustChangePassword ? { path: '/password', query: { next } } : next)
  } catch (err) {
    error.value = errorText(err)
  } finally {
    password.value = ''
    busy.value = false
  }
}
</script>

<template>
  <main class="auth-screen">
    <section class="auth-card" aria-labelledby="login-heading">
      <div class="brand"><span class="brand-mark" aria-hidden="true">双</span><strong>双海进销存</strong></div>
      <h1 id="login-heading">员工登录</h1>
      <p v-if="route.query.changed === '1'" class="notice" role="status">密码已修改，请使用新密码登录。</p>
      <form class="auth-form" @submit.prevent="signIn">
        <label>账号<input v-model.trim="username" name="username" autocomplete="username" autocapitalize="none" spellcheck="false" maxlength="64" required /></label>
        <label>密码<input v-model="password" name="password" type="password" autocomplete="current-password" maxlength="256" required /></label>
        <p v-if="error" class="error" role="alert">{{ error }}</p>
        <ElButton type="primary" native-type="submit" :loading="busy">登录</ElButton>
      </form>
    </section>
  </main>
</template>
