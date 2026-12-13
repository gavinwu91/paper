import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api, ApiError, clearCsrf } from './api'

export interface Account {
  username: string
  administrator: boolean
  enabled: boolean
  mustChangePassword: boolean
}

export const useAuthStore = defineStore('auth', () => {
  const account = ref<Account | null>(null)
  let checked = false
  let sessionRequest: Promise<void> | undefined
  let generation = 0

  function forget() {
    generation++
    account.value = null
    checked = true
    sessionRequest = undefined
    clearCsrf()
  }

  function restore(force = false) {
    if (sessionRequest) return sessionRequest
    if (checked && !force) return Promise.resolve()
    const current = generation
    const request = api<Account>('/auth/session').then((result) => {
      if (current !== generation) return
      account.value = result
      checked = true
    }).catch((error) => {
      if (current !== generation) return
      if (error instanceof ApiError && error.status === 401) forget()
      else throw error
    }).finally(() => { if (sessionRequest === request) sessionRequest = undefined })
    sessionRequest = request
    return request
  }

  async function login(username: string, password: string) {
    await api<void>('/auth/login', 'POST', new URLSearchParams({ username, password }))
    forget()
    await restore(true)
    if (!account.value) throw new ApiError(401, '未能建立登录会话，请检查浏览器 Cookie 和 HTTPS 设置。')
  }

  async function logout() {
    await api<void>('/auth/logout', 'POST')
    forget()
  }

  async function changePassword(currentPassword: string, newPassword: string) {
    await api<void>('/auth/password', 'POST', { currentPassword, newPassword })
    forget()
  }

  return { account, restore, forget, login, logout, changePassword }
})
