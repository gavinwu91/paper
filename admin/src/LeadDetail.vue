<script setup lang="ts">
import { ref, watch } from 'vue'
import { CHANNELS, METHOD_LABEL, RESULTS, addActivity, catColor, catLabel, fetchLead, fetchNearby, mask, money, type Lead, type LeadDetail } from './leads'

const props = defineProps<{ id: number }>()
const emit = defineEmits<{ route: [center: Lead, stops: Lead[]]; changed: []; open: [id: number] }>()

const detail = ref<LeadDetail>()
const error = ref('')
const revealed = ref(new Set<number>())
const channel = ref('电话')
const result = ref('未接通')
const note = ref('')
const next = ref('')
const busy = ref(false)
const planning = ref(false)
let version = 0

async function load() {
  const v = ++version
  error.value = ''
  try {
    const d = await fetchLead(props.id)
    if (v === version) { detail.value = d; revealed.value = new Set() }
  } catch (e) { if (v === version) error.value = e instanceof Error ? e.message : '读取失败' }
}
watch(() => props.id, load, { immediate: true })

async function submit() {
  if (!detail.value || busy.value) return
  busy.value = true
  try {
    await addActivity(props.id, { channel: channel.value, result: result.value, note: note.value.trim() || undefined, nextDate: next.value || null })
    note.value = ''; next.value = ''
    await load()
    emit('changed')
  } catch (e) { error.value = e instanceof Error ? e.message : '保存失败' }
  finally { busy.value = false }
}

async function route() {
  const l = detail.value?.lead
  if (!l?.LNG || !l?.LAT) return
  planning.value = true
  try { emit('route', l, await fetchNearby(l.LNG, l.LAT, l.ID)) }
  catch (e) { error.value = e instanceof Error ? e.message : '读取失败' }
  finally { planning.value = false }
}
const typeLabel: Record<string, string> = { phone: '座机', mobile: '手机', email: '邮箱', website: '官网', wechat: '微信', form: '表单' }
const sourceLabel: Record<string, string> = { amap: '高德地图', ccgp: '中国政府采购网', open_data: '政府开放数据', website: '官网', manual: '手工录入' }
</script>

<template>
  <div class="lead-detail">
    <p v-if="error" class="err">{{ error }}</p>
    <template v-if="detail">
      <div class="head">
        <span class="tag" :style="{ background: catColor(detail.lead.CATEGORY) }">{{ catLabel(detail.lead.CATEGORY) }}</span>
        <span class="score" :class="{ hot: detail.lead.SCORE >= 60 }">{{ detail.lead.SCORE }} 分</span>
        <span class="status">{{ detail.lead.STATUS }}</span>
      </div>
      <h2>{{ detail.lead.NAME }}</h2>
      <p class="muted">{{ [detail.lead.SUB_CATEGORY, detail.lead.SCALE_NOTE, detail.lead.DISTRICT, detail.lead.ADDRESS].filter(Boolean).join(' · ') }}</p>
      <p v-if="detail.lead.CHAIN_SIZE && detail.lead.CHAIN_SIZE >= 3" class="chain">
        连锁品牌「{{ detail.lead.BRAND }}」在北京共 {{ detail.lead.CHAIN_SIZE }} 家门店，拿下总部可批量供货
      </p>

      <h3>联系方式</h3>
      <p v-if="!detail.contacts.length" class="muted">暂无公开联系方式，可上门拜访。</p>
      <ul class="contacts">
        <li v-for="c in detail.contacts" :key="c.ID" :class="{ dnc: c.DO_NOT_CONTACT }">
          <span class="ctype">{{ typeLabel[c.CONTACT_TYPE] ?? c.CONTACT_TYPE }}</span>
          <template v-if="c.IS_PERSONAL && !revealed.has(c.ID)">
            {{ mask(c.CONTACT_VALUE) }} <button class="link" @click="revealed.add(c.ID)">显示</button>
            <small>疑似个人号码，仅限一对一业务联系，不群发</small>
          </template>
          <a v-else-if="c.CONTACT_TYPE === 'phone' || c.CONTACT_TYPE === 'mobile'" :href="'tel:' + c.CONTACT_VALUE">{{ c.CONTACT_VALUE }}</a>
          <a v-else-if="c.CONTACT_TYPE === 'email'" :href="'mailto:' + c.CONTACT_VALUE">{{ c.CONTACT_VALUE }}</a>
          <a v-else-if="c.CONTACT_TYPE === 'website'" :href="c.CONTACT_VALUE" target="_blank" rel="noopener">{{ c.CONTACT_VALUE }}</a>
          <span v-else>{{ c.CONTACT_VALUE }}</span>
          <small v-if="c.PURPOSE !== '未知'">{{ c.PURPOSE }}</small>
          <small v-if="c.DO_NOT_CONTACT">勿扰</small>
        </li>
      </ul>

      <button class="primary" :disabled="planning || !detail.lead.LNG" @click="route">
        {{ planning ? '计算中…' : '🧭 规划周边 2km 拜访路线' }}
      </button>

      <template v-if="detail.managedBy?.length">
        <h3>物业管理方（推测）</h3>
        <p class="muted">写字楼的纸品通常由物业采购，先联系物业。</p>
        <button v-for="m in detail.managedBy" :key="m.ID" class="rel" @click="emit('open', m.ID)">
          <b>{{ m.NAME }}</b><small>{{ METHOD_LABEL[m.METHOD] ?? m.METHOD }} · 可信度 {{ m.CONFIDENCE }}{{ m.PHONE ? ' · ' + m.PHONE.split(',')[0] : '' }}</small>
        </button>
      </template>
      <template v-if="detail.manages?.length">
        <h3>管理的写字楼（推测 {{ detail.manages.length }} 栋）</h3>
        <div class="chips"><button v-for="m in detail.manages" :key="m.ID" :title="METHOD_LABEL[m.METHOD]" @click="emit('open', m.ID)">{{ m.NAME }}</button></div>
      </template>

      <template v-if="detail.tenders.length">
        <h3>招投标记录</h3>
        <div v-for="t in detail.tenders" :key="t.ID" class="tender">
          <a :href="t.URL" target="_blank" rel="noopener">{{ t.TITLE }}</a>
          <p class="muted">{{ [t.PUBLISH_DATE, t.NOTICE_TYPE, t.BUDGET ? '预算 ' + money(t.BUDGET) : '', t.AMOUNT ? '成交 ' + money(t.AMOUNT) : ''].filter(Boolean).join(' · ') }}</p>
          <p v-if="t.WINNER" class="muted">中标方（同行）：{{ t.WINNER }}</p>
          <p v-if="t.CONTRACT_END_DATE" class="chain">合同 {{ t.CONTRACT_END_DATE }} 到期，提前两个月接触</p>
        </div>
      </template>

      <template v-if="detail.brandStores.length">
        <h3>同品牌门店</h3>
        <div class="chips"><button v-for="s in detail.brandStores" :key="s.ID" @click="emit('open', s.ID)">{{ s.NAME }} · {{ s.SCORE }}</button></div>
      </template>

      <h3>记录跟进</h3>
      <form class="act" @submit.prevent="submit">
        <select v-model="channel"><option v-for="c in CHANNELS" :key="c">{{ c }}</option></select>
        <select v-model="result"><option v-for="r in RESULTS" :key="r">{{ r }}</option></select>
        <input v-model="next" type="date" title="下次联系">
        <textarea v-model="note" maxlength="1000" placeholder="沟通内容：现在用什么纸、价格、谁负责采购…"></textarea>
        <button class="primary" :disabled="busy">{{ busy ? '保存中…' : '保存' }}</button>
      </form>
      <p v-for="a in detail.activities" :key="a.ID" class="log">
        {{ [a.CREATED_AT?.slice(0, 16).replace('T', ' '), a.AGENT, a.CHANNEL, a.RESULT, a.NOTE, a.NEXT_DATE ? '下次 ' + a.NEXT_DATE : ''].filter(Boolean).join(' · ') }}
      </p>

      <h3>数据来源</h3>
      <p v-for="s in detail.sources" :key="s.SOURCE + s.SOURCE_REF" class="muted">
        <a v-if="s.URL" :href="s.URL" target="_blank" rel="noopener">{{ sourceLabel[s.SOURCE] ?? s.SOURCE }}</a>
        <span v-else>{{ sourceLabel[s.SOURCE] ?? s.SOURCE }}</span> · 采集于 {{ s.FETCHED_AT?.slice(0, 10) }}
      </p>
    </template>
    <p v-else-if="!error" class="muted">正在读取…</p>
  </div>
</template>

<style scoped>
.lead-detail h2 { margin: 6px 0 2px; font-size: 1.25rem }
.lead-detail h3 { margin: 18px 0 6px; font-size: .95rem; color: #3b5675 }
.head { display: flex; gap: 8px; align-items: center }
.tag { color: #fff; padding: 1px 8px; border-radius: 10px; font-size: .8rem }
.score { font-weight: 700; color: #53667a }
.score.hot { color: #e8590c }
.status { font-size: .8rem; color: #53667a; border: 1px solid #c4d6e8; padding: 0 6px; border-radius: 8px }
.muted { color: #5d6f82; font-size: .88rem; margin: 2px 0 }
.chain { background: #fff4e6; color: #a34d00; padding: 6px 10px; border-radius: 6px; font-size: .88rem }
.contacts { list-style: none; padding: 0; margin: 0 }
.contacts li { padding: 4px 0; display: flex; gap: 8px; flex-wrap: wrap; align-items: baseline }
.contacts li.dnc { text-decoration: line-through; opacity: .6 }
.contacts small { color: #8a5a00; font-size: .75rem }
.ctype { font-size: .78rem; color: #fff; background: #3b5675; padding: 0 6px; border-radius: 4px }
button.link { border: 0; background: none; color: #1971c2; padding: 0; text-decoration: underline }
button.primary { background: #12355d; color: #fff; border: 0; margin-top: 10px }
button.primary:disabled { opacity: .6 }
.tender { border-left: 3px solid #339af0; padding-left: 8px; margin: 8px 0 }
button.rel { display: block; width: 100%; text-align: left; margin: 4px 0; background: rgba(105, 219, 124, .12); color: inherit; border-color: rgba(105, 219, 124, .4) }
button.rel small { display: block; opacity: .75; font-size: .75rem }
.chips { display: flex; flex-wrap: wrap; gap: 6px }
.chips button { font-size: .8rem; padding: 3px 8px }
.act { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 6px }
.act textarea { grid-column: 1 / -1; min-height: 60px }
.act button { grid-column: 1 / -1 }
.log { font-size: .85rem; border-bottom: 1px dashed #dbe4ee; margin: 4px 0; padding-bottom: 4px }
.err { color: #c92a2a }
</style>
