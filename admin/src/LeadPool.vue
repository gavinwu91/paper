<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'
import LeadDetail from './LeadDetail.vue'
import { CATEGORIES, DISTRICTS, catColor, catLabel, fetchLeads, type Lead } from './leads'

const props = defineProps<{ focus?: number }>()
const STATUSES = ['新线索', '已分配', '跟进中', '已转客户', '无效', '勿扰']
const f = reactive({ q: '', category: '', district: '', status: '', minScore: 0, hasPhone: true })
const page = ref(1)
const size = 50
const total = ref(0)
const items = ref<Lead[]>([])
const selected = ref<number | undefined>(props.focus)
const loading = ref(false)
const error = ref('')
let version = 0

async function load() {
  const v = ++version
  loading.value = true; error.value = ''
  try {
    const r = await fetchLeads({ ...f, minScore: f.minScore || undefined }, page.value, size)
    if (v === version) { items.value = r.items; total.value = r.total }
  } catch (e) { if (v === version) error.value = e instanceof Error ? e.message : '读取失败' }
  finally { if (v === version) loading.value = false }
}
let timer: number | undefined
watch(f, () => { clearTimeout(timer); timer = window.setTimeout(() => { page.value = 1; load() }, 250) })
watch(page, load)
onMounted(load)
const pages = () => Math.max(1, Math.ceil(total.value / size))
</script>

<template>
  <div class="pool">
    <div class="box list">
      <h1>线索池</h1>
      <div class="filters">
        <input v-model="f.q" type="search" placeholder="名称、地址、电话、品牌">
        <select v-model="f.category"><option value="">全部类别</option><option v-for="(m, c) in CATEGORIES" :key="c" :value="c">{{ m.label }}</option></select>
        <select v-model="f.district"><option value="">全部区县</option><option v-for="d in DISTRICTS" :key="d">{{ d }}</option></select>
        <select v-model="f.status"><option value="">全部状态</option><option v-for="s in STATUSES" :key="s">{{ s }}</option></select>
        <label>评分 ≥ {{ f.minScore }}<input v-model.number="f.minScore" type="range" min="0" max="90" step="10"></label>
        <label class="check"><input v-model="f.hasPhone" type="checkbox"> 只看有座机</label>
      </div>
      <p class="muted">{{ loading ? '正在读取…' : `共 ${total.toLocaleString()} 条，按评分排序` }}</p>
      <p v-if="error" class="err">{{ error }}</p>
      <table>
        <thead><tr><th>分</th><th>名称</th><th>类别</th><th>区</th><th>座机</th><th>连锁</th><th>状态</th></tr></thead>
        <tbody>
          <tr v-for="r in items" :key="r.ID" :class="{ on: r.ID === selected }" @click="selected = r.ID">
            <td><b :class="{ hot: r.SCORE >= 60 }">{{ r.SCORE }}</b></td>
            <td>{{ r.NAME }}<small>{{ r.ADDRESS }}</small></td>
            <td><i :style="{ background: catColor(r.CATEGORY) }"></i>{{ catLabel(r.CATEGORY) }}</td>
            <td>{{ r.DISTRICT }}</td>
            <td>{{ r.PHONE?.split(',')[0] }}</td>
            <td>{{ r.CHAIN_SIZE && r.CHAIN_SIZE >= 3 ? r.CHAIN_SIZE + ' 家' : '' }}</td>
            <td>{{ r.STATUS }}</td>
          </tr>
        </tbody>
      </table>
      <div class="pager">
        <button :disabled="page <= 1" @click="page--">上一页</button>
        <span>{{ page }} / {{ pages() }}</span>
        <button :disabled="page >= pages()" @click="page++">下一页</button>
      </div>
    </div>
    <div class="box">
      <LeadDetail v-if="selected" :id="selected" @changed="load" @open="id => selected = id" @route="() => {}" />
      <template v-else><h2>详情</h2><p class="muted">点击左侧一条线索，查看联系方式、记录跟进结果。</p></template>
    </div>
  </div>
</template>

<style scoped>
.pool { display: grid; grid-template-columns: minmax(0, 3fr) minmax(320px, 2fr); gap: 16px; padding: 16px clamp(8px, 3vw, 40px) }
.box { background: #fff; border-radius: 14px; padding: 18px; min-width: 0 }
.list { overflow: auto }
.filters { display: flex; flex-wrap: wrap; gap: 8px; align-items: center }
.filters input[type=search] { flex: 1 1 200px; padding: 7px }
.filters select { padding: 6px }
.filters label { font-size: .85rem; display: flex; gap: 6px; align-items: center }
table { width: 100%; border-collapse: collapse; font-size: .88rem; margin-top: 8px }
th { text-align: left; color: #53667a; font-weight: 600; border-bottom: 2px solid #dbe4ee; padding: 6px }
td { border-bottom: 1px solid #eef2f6; padding: 6px; vertical-align: top }
td small { display: block; color: #7a8a9b; font-size: .75rem }
td i { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 4px }
tr { cursor: pointer }
tr:hover td, tr.on td { background: #edf5ff }
b.hot { color: #e8590c }
.pager { display: flex; gap: 12px; align-items: center; justify-content: center; margin-top: 12px }
.muted { color: #5d6f82; font-size: .85rem }
.err { color: #c92a2a }
.check { white-space: nowrap }
@media (max-width: 900px) { .pool { grid-template-columns: 1fr } }
</style>
