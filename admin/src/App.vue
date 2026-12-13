<script setup lang="ts">
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref } from 'vue'
import { api, save, type Row, type CustomerDetail, type InquiryDetail } from './api'
import SiteContact from './SiteContact.vue'
// 地图和图表库较大，按需加载
const LeadMap = defineAsyncComponent(() => import('./LeadMap.vue'))
const LeadPool = defineAsyncComponent(() => import('./LeadPool.vue'))
const LeadInsights = defineAsyncComponent(() => import('./LeadInsights.vue'))
const LeadHex3D = defineAsyncComponent(() => import('./LeadHex3D.vue'))
const PropertyNetwork = defineAsyncComponent(() => import('./PropertyNetwork.vue'))
const tabs = {map:'获客地图',hex:'立体热力',property:'物业网络',pool:'线索池',insights:'数据洞察',inbox:'询价收件箱',due:'待跟进',customers:'客户档案',site:'官网内容'}
const leadViews = ['map','hex','property','pool','insights','site']
const focusLead = ref<number>()
type View = keyof typeof tabs
const states = ['待联系','已联系','已报价','已成交','暂缓']
const view = ref<View>('map')
const rows = ref<Row[]>([])
const query = ref('')
const status = ref('')
const message = ref('')
const loading = ref(false)
const busy = ref(false)
const inquiry = ref<InquiryDetail>()
const customer = ref<CustomerDetail>()
const note = ref('')
const next = ref('')
const stage = ref('')
let listVersion = 0
let detailVersion = 0

const filtered = computed(() => rows.value.filter(r =>
  (!status.value || status.value === r.STATUS) &&
  [r.COMPANY,r.CONTACT,r.SOURCE,r.DISTRICT,r.ID].some(v=>String(v ?? '').toLowerCase().includes(query.value.trim().toLowerCase()))
))
function report(error:unknown) { message.value = error instanceof Error ? error.message : '请求失败' }
async function refresh() {
  const version = ++listVersion
  loading.value = true
  try {
    const data = await api<Row[]>(view.value === 'customers' ? 'customers' : 'inquiries?due=' + (view.value === 'due'))
    if (version === listVersion) rows.value = data
  } catch(e) { if (version === listVersion) report(e) }
  finally { if (version === listVersion) loading.value = false }
}
function switchView(key:View) {
  detailVersion++
  view.value = key
  inquiry.value = undefined
  customer.value = undefined
  query.value = status.value = message.value = ''
  rows.value = []
  if (!leadViews.includes(key)) refresh()
  else listVersion++
}
async function open(row:Row, isCustomer = false) {
  const version = ++detailVersion
  message.value = ''
  inquiry.value = undefined
  customer.value = undefined
  try {
    if (isCustomer) {
      const data = await api<CustomerDetail>('customers/' + row.ID)
      if (version !== detailVersion) return
      customer.value = data
    } else {
      const data = await api<InquiryDetail>('inquiries/' + row.ID)
      if (version !== detailVersion) return
      inquiry.value = data
      stage.value = data.inquiry.STATUS || states[0]
      next.value = data.inquiry.NEXT_DATE || ''
    }
    note.value = ''
  } catch(e) { if (version === detailVersion) report(e) }
}
async function submit() {
  const c = customer.value?.customer
  const row = c || inquiry.value?.inquiry
  if (!row || busy.value || !note.value.trim()) return
  const version = detailVersion
  busy.value = true
  try {
    if (c) await save('customers/'+row.ID+'/notes',{note:note.value.trim()})
    else await save('inquiries/'+row.ID+'/followups',{note:note.value.trim(),status:stage.value,nextDate:next.value || null})
    if (version === detailVersion) await open(row,Boolean(c))
    await refresh()
    if (!message.value) message.value = '记录已保存'
  } catch(e) { report(e) }
  finally { busy.value = false }
}
const current = computed(()=>customer.value?.customer || inquiry.value?.inquiry)
const history = computed(()=>customer.value?.notes || inquiry.value?.history || [])
function openLead(e:Event) { focusLead.value = (e as CustomEvent<number>).detail; switchView('pool') }
onMounted(() => { if (!leadViews.includes(view.value)) refresh(); window.addEventListener('open-lead', openLead) })
onBeforeUnmount(() => window.removeEventListener('open-lead', openLead))
</script>

<template>
  <header><strong>海盛鼎铭 · 销售管理</strong><a href="/logout">退出登录</a></header>
  <nav aria-label="工作台栏目"><button v-for="(label,key) in tabs" :key="key" :aria-pressed="view===key" @click="switchView(key)">{{label}}</button></nav>
  <p id="message" role="status">{{message}}</p>
  <SiteContact v-if="view==='site'" />
  <LeadMap v-else-if="view==='map'" />
  <LeadPool v-else-if="view==='pool'" :focus="focusLead" />
  <LeadInsights v-else-if="view==='insights'" />
  <LeadHex3D v-else-if="view==='hex'" />
  <PropertyNetwork v-else-if="view==='property'" />
  <main v-else>
    <section><h1>{{tabs[view]}}</h1>
      <label>搜索<input id="query" v-model="query" type="search" placeholder="单位、联系方式、地区或来源"></label>
      <label v-if="view!=='customers'">询价状态<select id="status" v-model="status"><option value="">全部状态</option><option v-for="s in states" :key="s">{{s}}</option></select></label>
      <p id="count" aria-live="polite">{{loading ? '正在读取…' : filtered.length + (view==='customers' ? ' 位客户' : ' 条询价')}}</p>
      <div id="list"><button v-for="r in filtered" :key="r.ID" @click="open(r,view==='customers')">{{r.COMPANY}} · {{view==='customers' ? r.INQUIRIES+' 次询价' : r.STATUS+' · '+(view==='due' ? r.NEXT_DATE || '待首次联系' : r.CREATED_AT?.slice(0,10))}}</button></div>
      <p v-if="!loading && !filtered.length">没有符合条件的记录。</p>
    </section>
    <section aria-label="详情"><template v-if="current">
      <h2>{{current.COMPANY}}</h2><p>回复方式：{{current.CONTACT}}</p>
      <template v-if="inquiry"><p>{{[current.SCENE,current.DISTRICT,current.SOURCE,current.STATUS].filter(Boolean).join(' · ')}}</p>
        <h3>采购需求</h3><p v-for="item in inquiry.items" :key="item.PRODUCT">{{[item.PRODUCT,item.QUANTITY,item.SPEC].filter(Boolean).join(' · ')}}</p><p>{{current.NOTES}}</p>
      </template>
      <h3>历史询价</h3><button v-for="r in customer?.inquiries || inquiry?.related" :key="r.ID" @click="open(r)">{{[r.CREATED_AT?.slice(0,10),r.SOURCE,r.STATUS].filter(Boolean).join(' · ')}}</button>
      <h3>{{customer ? '客户备注' : '跟进记录'}}</h3><p v-for="(h,i) in history" :key="i">{{[h.CREATED_AT,h.AGENT,h.STATUS,h.NOTE,h.NEXT_DATE].filter(Boolean).join(' · ')}}</p>
      <form @submit.prevent="submit"><template v-if="inquiry"><label>状态 <select v-model="stage"><option v-for="s in states" :key="s">{{s}}</option></select></label><label>下次联系 <input v-model="next" type="date"></label></template>
        <label>{{customer ? '新增业务备注' : '沟通记录或报价'}}<textarea v-model="note" required maxlength="1000"></textarea></label>
        <button :disabled="busy || !note.trim()">{{busy ? '保存中…' : '保存记录'}}</button>
      </form></template><template v-else><h2>详情</h2><p>选择一条记录查看详情。</p></template>
    </section>
  </main>
</template>
