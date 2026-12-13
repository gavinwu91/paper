<script setup lang="ts">
import { ElButton } from 'element-plus'
import { onMounted, ref } from 'vue'
import { api, errorText } from './api'
import type { Account } from './authStore'

type Edit = { kind: 'create' | 'reset' | 'status'; username: string; enabled?: boolean }
const accounts = ref<Account[]>([])
const edit = ref<Edit | null>(null)
const temporaryPassword = ref('')
const busy = ref(false)
const error = ref('')
const notice = ref('')

async function load() {
  try { accounts.value = await api<Account[]>('/auth/accounts') }
  catch (err) { error.value = errorText(err) }
}

function open(value: Edit | null) {
  edit.value = value
  temporaryPassword.value = ''
  error.value = ''
  notice.value = ''
}

async function save() {
  if (!edit.value || busy.value) return
  busy.value = true
  error.value = ''
  const { kind, username, enabled } = edit.value
  const path = '/auth/accounts/' + encodeURIComponent(username)
  try {
    if (kind === 'create') await api<Account>('/auth/accounts', 'POST', { username, temporaryPassword: temporaryPassword.value })
    if (kind === 'reset') await api<void>(path + '/reset-password', 'POST', { temporaryPassword: temporaryPassword.value })
    if (kind === 'status') await api<void>(path + '/status', 'PUT', { enabled })
    open(null)
    notice.value = kind === 'reset' ? '临时密码已更新，员工需要重新登录。' : '账号已更新。'
    await load()
  } catch (err) { error.value = errorText(err) }
  finally { busy.value = false }
}

onMounted(load)
</script>

<template>
  <header class="page-heading"><h1>员工账号</h1><ElButton type="primary" :disabled="busy" @click="open({ kind: 'create', username: '' })">新增员工</ElButton></header>
  <p v-if="notice" class="notice" role="status">{{ notice }}</p>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <section v-if="edit" class="panel editor" aria-labelledby="account-editor">
    <h2 id="account-editor">{{ edit.kind === 'create' ? '新增员工' : edit.kind === 'reset' ? '重置密码' : '确认账号状态' }}</h2>
    <form @submit.prevent="save">
      <fieldset :disabled="busy">
        <div class="form-grid">
          <label v-if="edit.kind === 'create'">员工账号<input v-model.trim="edit.username" autocomplete="off" autocapitalize="none" maxlength="64" required /></label>
          <p v-else-if="edit.kind === 'status'">{{ edit.enabled ? '启用' : '停用' }} {{ edit.username }}？<span v-if="!edit.enabled">停用后，已有会话将失效。</span></p>
          <p v-else>账号 {{ edit.username }} 的已有会话将失效。</p>
          <label v-if="edit.kind !== 'status'">临时密码<input v-model="temporaryPassword" type="password" autocomplete="new-password" minlength="15" maxlength="256" required /><small>使用 15–128 个字符。员工首次登录时必须修改。</small></label>
        </div>
      </fieldset>
      <div class="actions"><ElButton :disabled="busy" @click="open(null)">取消</ElButton><ElButton :type="edit.kind === 'status' && !edit.enabled ? 'danger' : 'primary'" native-type="submit" :loading="busy">确认</ElButton></div>
    </form>
  </section>
  <section class="panel table-wrap" aria-label="账号列表">
    <table>
      <thead><tr><th scope="col">账号</th><th scope="col">身份</th><th scope="col">状态</th><th scope="col">操作</th></tr></thead>
      <tbody><tr v-for="account in accounts" :key="account.username">
        <td>{{ account.username }}</td><td>{{ account.administrator ? '管理员' : '员工' }}</td>
        <td>{{ !account.enabled ? '已停用' : account.mustChangePassword ? '待修改初始密码' : '已启用' }}</td>
        <td v-if="!account.administrator">
          <ElButton link type="primary" :disabled="busy" @click="open({ kind: 'reset', username: account.username })">重置密码</ElButton>
          <ElButton link :type="account.enabled ? 'danger' : 'primary'" :disabled="busy" @click="open({ kind: 'status', username: account.username, enabled: !account.enabled })">{{ account.enabled ? '停用' : '启用' }}</ElButton>
        </td>
        <td v-else>—</td>
      </tr></tbody>
    </table>
  </section>
</template>
