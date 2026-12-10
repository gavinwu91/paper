<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, save } from './api'
import GuideEditor from './GuideEditor.vue'
const phone = ref('')
const email = ref('')
const ready = ref(false)
const busy = ref(false)
const message = ref('')
async function load() {
  busy.value = true
  try {
    const value = await api<{phone:string; email:string}>('site/contact')
    phone.value = value.phone
    email.value = value.email
    ready.value = true
    message.value = ''
  } catch { message.value = '读取失败，请重试。' }
  finally { busy.value = false }
}
async function publish() {
  busy.value = true
  try {
    await save('site/contact', {phone:phone.value.trim(), email:email.value.trim()})
    message.value = '已发布，刷新官网即可查看。'
  } catch { message.value = '发布失败，请检查联系方式后重试。' }
  finally { busy.value = false }
}
onMounted(load)
</script>
<template>
  <main><section><h1>官网联系方式</h1>
    <p>保存后会公开显示在官网页脚。清空字段可撤下该联系方式。</p>
    <form v-if="ready" @submit.prevent="publish">
      <label>业务电话 <input type="tel" v-model="phone" maxlength="40"></label>
      <label>业务邮箱 <input type="email" v-model="email" maxlength="160"></label>
      <button :disabled="busy">发布联系方式</button>
    </form>
    <button v-else :disabled="busy" @click="load">{{busy ? '读取中…' : '重新读取'}}</button>
    <p role="status">{{message}}</p>
  </section><GuideEditor/></main>
</template>
