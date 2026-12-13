<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { ArrowDown, ArrowLeft, ArrowRight, BedDouble, BriefcaseBusiness, Building2, Check, ClipboardList, Copy, Menu, Plus, Utensils, X } from 'lucide-vue-next'
import { company as defaults, products, productPath, scenes } from './catalog.js'
import PropertyRoute from './PropertyRoute.vue'
import BeijingMap from './BeijingMap.vue'
import GulfMarket from './GulfMarket.vue'
import PaperCompare from './PaperCompare.vue'
import PaperCity from './PaperCity.vue'
import FieldGuide from './FieldGuide.vue'
import { places } from './city.js'
import { mountMotion } from './motion.js'
import { loadPublicContact, sendInquiry } from './api.js'
const company = ref({ ...defaults })

const props = defineProps({ path: { type: String, required: true }, initialSelection: { type: String, default: '' } })
const product = products.find(({ id }) => productPath(id) === props.path.replace(/\/?$/, '/'))
const tide = ['/tide', '/tide/'].includes(props.path)
const city = ['/city', '/city/'].includes(props.path)
const propertyPage = ['/solutions/property', '/solutions/property/'].includes(props.path)
const property = scenes.find(scene => scene.name === '楼宇物业')
const orderedScenes = [property, ...scenes.filter(scene => scene !== property)]
const home = props.path === '/' || tide || city
const nav = [['products', '产品中心'], ['solutions', '场景方案'], ['guide', '采购指南'], ['beijing', '北京配送'], ['gulf', '海湾市场'], ['about', '关于我们']]
const categories = ['全部品类', ...new Set(products.map(({ category }) => category))]
const category = ref(categories[0])
const menuOpen = ref(false)
const scenario = shallowRef(property)
const icons = { BedDouble, Utensils, Building2, BriefcaseBusiness }
const selected = ref(products.some(({ id }) => id === props.initialSelection) ? [props.initialSelection] : [])
const useCase = ref(propertyPage ? property.name : '')
const amounts = ref({})
const specs = ref({})
const guideChapter = ref(0)
const buyer = ref('')
const contact = ref('')
const districtName = ref('')
const busy = ref(false)
let lastPayload = ''
let requestId = ''
async function submitInquiry() {
  if (busy.value || !selectedProducts.value.length) return
  busy.value = true
  copyStatus.value = ''
  try {
    const query = new URLSearchParams(location.search)
    const payload = JSON.stringify({
      company: buyer.value.trim(), contact: contact.value.trim(), district: districtName.value,
      notes: notes.value, scene: useCase.value, source: (query.get('utm_source') || '官网').slice(0,150),
      items: selectedProducts.value.map(p => ({product:p.name, quantity: amounts.value[p.id]?.trim() || '待确认', spec: specs.value[p.id] || ''}))
    })
    if (payload !== lastPayload) { requestId = crypto.randomUUID(); lastPayload = payload }
    const receipt = await sendInquiry({...JSON.parse(payload), id:requestId})
    if (receipt.id !== requestId) throw Error()
    copyStatus.value = '询价已收到，编号 ' + receipt.id
  } catch { copyStatus.value = '未能确认提交，请重试或复制采购清单。' }
  finally { busy.value = false }
}
const notes = ref('')
const copyStatus = ref('')
const checklist = ref(null)
const filtered = computed(() => category.value === categories[0] ? products : products.filter(p => p.category === category.value))
const selectedProducts = computed(() => products.filter(p => selected.value.includes(p.id)))
const listText = computed(() => selectedProducts.value.length ? [
  '海盛鼎铭｜生活用纸采购清单',
  '采购品类：' + selectedProducts.value.map(p => p.name).join('、'),
  '使用场景：' + (useCase.value || '待填写'),
  '收货区域：' + (districtName.value.trim() || '待填写'),
  ...selectedProducts.value.map(p => [p.name, amounts.value[p.id] || '用量待确认', specs.value[p.id]].filter(Boolean).join(' · ')),
  '规格或其他要求：' + (notes.value.trim() || '待确认'),
].join('\n') : '')

let cleanMotion
const selectionKey = 'haisheng:products'
function restoreSelection() {
  try {
    const ids = JSON.parse(sessionStorage.getItem(selectionKey))
    if (Array.isArray(ids)) selected.value = products.filter(p => ids.includes(p.id)).map(p => p.id)
  } catch { /* Storage is optional in private browsing. */ }
}
function restoreOnBack(event) {
  if (event.persisted) restoreSelection()
}
function toggleProduct(id) {
  selected.value = selected.value.includes(id)
    ? selected.value.filter(value => value !== id)
    : [...selected.value, id]
}
onMounted(() => {
  restoreSelection()
  window.addEventListener('pageshow', restoreOnBack)
  watch(selected, ids => {
    copyStatus.value = ''
    try { sessionStorage.setItem(selectionKey, JSON.stringify(ids)) } catch { /* Keep in memory. */ }
  })
  cleanMotion = mountMotion(document.querySelector('#app'))
  loadPublicContact().then(({ phone, email }) => {
    if (typeof phone === 'string' && typeof email === 'string') company.value = { ...defaults, phone, email }
  }).catch(() => { /* Keep the prerendered contact fallback when previewing offline. */ })
  if (!home) return
  const url = new URL(location.href)
  const id = url.searchParams.get('product')
  if (products.some(p => p.id === id)) {
    selected.value = [...new Set([...selected.value, id])]
    // Consume the detail-page action once so refresh respects later removals.
    url.searchParams.delete('product')
    history.replaceState(history.state, '', url)
    nextTick(() => document.getElementById('inquiry')?.scrollIntoView())
  }
})

onUnmounted(() => {
  window.removeEventListener('pageshow', restoreOnBack)
  cleanMotion?.()
})

function choosePlace(place, estimate) {
  if (estimate) amounts.value[estimate.id] = estimate.quantity
  selected.value = [...new Set([...selected.value, ...place.ids])]
  useCase.value = place.name
  copyStatus.value = ''
}
function useGuideSpec(id, spec) {
  selected.value = [...new Set([...selected.value, id])]
  specs.value[id] = spec
  copyStatus.value = ''
}
function selectScene() {
  selected.value = [...new Set([...selected.value, ...scenario.value.ids])]
  useCase.value = scenario.value.name
  copyStatus.value = ''
}
function useDeliveryDistrict(name) {
  if (useCase.value === '海湾采购') useCase.value = ''
  districtName.value = '北京市' + name + '区'
  copyStatus.value = ''
}
async function copyList() {
  try {
    await navigator.clipboard.writeText(listText.value)
    copyStatus.value = '采购清单已复制。'
  } catch {
    checklist.value?.focus()
    checklist.value?.select()
    copyStatus.value = '清单已选中，请使用设备的复制功能。'
  }
}
</script>

<template>
  <a class="skip" href="#main">跳到正文</a>
  <header @keydown.esc="menuOpen = false; $refs.menuButton.focus()" class="site-header" :class="{ 'tide-header': tide }">
    <div class="wrap header-inner">
      <a href="/" class="brand"><img src="/brand.svg" width="40" height="40" alt=""><span>海盛鼎铭<small lang="en">HAISHENG PAPER</small></span></a>
      <button ref="menuButton" class="menu-btn" type="button" :aria-expanded="menuOpen" aria-controls="site-nav" @click="menuOpen = !menuOpen"><X v-if="menuOpen" :size="23"/><Menu v-else :size="23"/><span class="sr-only">网站导航</span></button>
      <nav id="site-nav" :class="{ open: menuOpen }" aria-label="主导航">
        <a v-for="([id, label], index) in nav" :style="{ '--reveal-index': index }" :key="id" :href="(home ? '' : '/') + '#' + id" @click="menuOpen = false">{{ label }}</a>
      </nav>
      <a v-if="city" class="city-catalog" @click="menuOpen = false" href="#products">产品目录</a>
      <a class="button header-cta" data-pointer-motion :href="(home || propertyPage ? '' : '/') + '#inquiry'" @click="menuOpen = false">采购询价 <span aria-live="polite" class="list-count"><span v-if="selected.length" :key="selected.length">{{ selected.length }}<span class="sr-only">种已选</span></span><ArrowRight v-else :size="16"/></span></a>
    </div>
  </header>

  <main id="main" :class="{ tide }">
    <template v-if="home">
      <PaperCity v-if="city" @choose="choosePlace" @tour="guideChapter=1"/>
      <section v-else-if="tide" class="tide-scroll" aria-labelledby="tide-title">
        <div class="tide-stage">
        <img class="wave" src="/images/paper-wave.webp" fetchpriority="high" alt="白色压纹纸卷舒展成海浪的概念图">
        <div class="wrap tide-inner">
          <div class="tide-copy"><p class="eyebrow">海盛鼎铭 · 北京商用生活用纸</p>
            <h1 id="tide-title">纸向<br><em>未来。</em></h1>
            <p>从一间客房，到一栋写字楼。<br>探索适合每个空间的日常用纸。</p>
            <a class="tide-button" href="#products">探索纸品 <ArrowDown :size="18"/></a>
          </div>
          <a class="wave-pin" :href="productPath('jumbo-roll')"><Plus :size="17"/> 探索大盘纸</a>
          <small>纸浪 · 材质概念图</small>
        </div>
        </div>
      </section>
      <section v-else class="hero" data-pointer-motion aria-labelledby="hero-title">
        <img class="hero-image" src="/images/hero.webp" width="1536" height="1024" fetchpriority="high" alt="">
        <div class="wrap hero-inner">
          <div class="hero-content">
            <p class="eyebrow hero-eyebrow"><span></span> 北京商用生活用纸供应</p>
            <h1 id="hero-title">海纳百川，<br><em><span>纸向未来。</span></em></h1>
            <p class="hero-description">为楼宇物业、酒店和餐饮供应大盘纸、擦手纸、抽纸等生活用纸。<br class="desktop">按纸架与用量选纸，把各点位需求汇成一张采购清单。</p>
            <div class="actions"><a class="button primary" href="/solutions/property/">查看物业用纸方案 <ArrowRight :size="19"/></a><a class="button outline" href="#inquiry">提交采购询价</a></div>
          </div>
          <div class="hero-caption"><a class="city-flight" href="/city/">
              <svg width="32" height="28" viewBox="0 0 36 30" fill="none" aria-hidden="true">
                <path d="M1 11 35 1 22 29 14 17Z" fill="#fff"/>
                <path d="m10 15 2 12 4-9L35 1Z" fill="#82baff"/>
                <path d="m12 27 4-9 4 5Z" fill="#4486eb"/>
              </svg>
              走进立体纸城 <ArrowRight :size="16"/>
            </a><span>纸品概念图 · 仅作示意</span></div>
        </div>
      </section>

      <section id="solutions" class="section solutions">
        <div class="wrap">
          <div class="section-head" data-reveal><div><p class="eyebrow">场景方案</p><h2>您的场所，需要哪些纸？</h2></div><p>按场所查看用纸组合，直接加入询价清单。</p></div>
          <div class="scene-layout" data-reveal>
            <div class="scene-tabs" aria-label="选择采购场景"><button v-for="item in orderedScenes" :key="item.name" type="button" :aria-pressed="scenario === item" @click="scenario = item"><component :is="icons[item.icon]" :size="21"/><span>{{ item.name }}</span><ArrowRight :size="17"/></button></div>
            <article class="scene-panel" :key="scenario.name" data-pointer-motion><component :is="icons[scenario.icon]" :size="40" class="scene-icon"/><h3>{{ scenario.name }}</h3><p>{{ scenario.intro }}</p>
              <div class="samples">
                <a v-for="(id, i) in scenario.ids" :key="id" :href="productPath(id)" :style="{ '--i': i }">
                  <img :src="'/images/' + id + '.webp'" alt="" loading="lazy" width="96" height="76">
                  {{ products.find(p => p.id === id).name }}
                </a>
              </div>
              <div class="actions"><a v-if="scenario === property" class="button outline" href="/solutions/property/">按点位巡楼选纸 <ArrowRight :size="18"/></a><a class="button primary" href="#inquiry" @click="selectScene"><Plus :size="18"/> 加入采购清单</a></div>
            </article>
          </div>
        </div>
      </section>

      <section id="products" class="section catalog">
        <div class="wrap">
          <div class="section-head" data-reveal>
            <div><p class="eyebrow">产品中心</p><h2>找到适合您场景的纸品</h2></div>
            <p>从客房到餐桌，按用途选型。<br>图片为品类示意，具体规格以采购确认信息为准。</p>
          </div>
          <div class="filters" aria-label="筛选纸品">
            <button v-for="item in categories" :key="item" type="button" :aria-pressed="category === item" @click="category = item">{{ item }}</button>
            <PaperCompare :first="filtered[0]" :selected="selected" inquiry="#inquiry" @toggle="toggleProduct"/>
          </div>
          <div class="product-grid" data-reveal>
            <article v-for="(item, index) in filtered" :key="item.id" class="product-card" :style="{ '--reveal-index': index }" data-pointer-motion>
              <a :href="productPath(item.id)" class="product-link">
                <div class="product-photo" :style="{ '--product-photo': 'paper-' + item.id }"><img :src="'/images/' + item.id + '.webp'" :alt="item.name + '示意图'" width="384" height="512" loading="lazy"><span>品类示意</span></div>
                <div class="product-info"><div><span class="category">{{ item.category }}</span><h3>{{ item.name }}</h3></div><span class="round-arrow"><ArrowRight :size="20"/></span></div>
              </a>
              <button class="quick-add" type="button" :aria-pressed="selected.includes(item.id)"
                :aria-label="item.name + '加入采购清单'" @click="toggleProduct(item.id)">
                <Check v-if="selected.includes(item.id)" :size="17"/><Plus v-else :size="17"/>
                {{ selected.includes(item.id) ? '已选' : '加入清单' }}
              </button>
            </article>
          </div>
        </div>
      </section>

      <section id="guide" class="section guide">
        <div class="wrap guide-layout" data-reveal>
          <div class="guide-cover">
            <img src="/images/napkins.webp" loading="lazy" alt="折叠餐巾纸的品类示意" width="384" height="512">
            <div><p class="eyebrow">采购指南</p><h2>第一次采购，<br>从哪里开始？</h2></div>
          </div>
          <div class="guide-stories">
            <article><h3>先看纸架，再选纸</h3><p>替换大盘纸时，记录纸架可容纳的最大卷径、卷宽和轴芯直径。选擦手纸时，再核对折叠方式和出纸口宽度。保留现用包装和纸架照片，方便双方逐项核对。</p></article>
            <article><h3>把一个月的用量算清楚</h3><p>按客房、餐桌和洗手间分别记录领用量。比如 10 个点位每周各用 2 包，四周合计 80 包。换算成箱数前，先确认每箱装几包，旺季用量单列。</p></article>
            <article><h3>让两份报价可以比较</h3><p>抽纸可按每百抽、卷纸可按同规格每卷比较。把层数、单张尺寸和每箱数量写在同一行，再核对含税、运费和收货条件。</p></article>
            <details class="buyer-question"><summary>纸架型号找不到，现场量哪里？</summary><p>大盘纸先拍纸架内部与旧卷标签。量一卷未使用纸的外径、卷宽、纸芯内径，分别标注毫米。手里只有半卷时，把外径记为“已用半卷”，再查纸架内可容纳的空间。擦手纸则另量纸盒内部宽度和折后纸张尺寸，记下折叠方式。</p><a class="text-link" href="/products/jumbo-roll/">查看大盘纸核对项 →</a></details>
            <details class="buyer-question"><summary>一箱便宜十元，每百抽也便宜吗？</summary><p>假设两款抽纸的尺寸、层数、含税和运费口径相同。甲每箱 100 元，20 包，每包 100 抽，每百抽 5 元。乙每箱 90 元，15 包，每包 100 抽，每百抽 6 元。算式是：箱价 ÷（每箱包数 × 每包抽数）× 100。这里的数字仅为换算示例。</p></details>
            <details class="buyer-question"><summary>物业统一采购、分楼收货，询价单怎么写？</summary><p>先在品类栏填总量，再在备注里分行写楼栋、分配数量、收货位置和时段。例如：大盘纸共 10 箱；A 座 6 箱送地下一层保洁库，B 座 4 箱送首层物业前台。如果两栋楼的纸架尺寸不同，将各自的尺寸写在对应楼栋后面。</p><a class="text-link" href="#inquiry">填写分楼收货要求 →</a></details>
            <a href="#inquiry" class="text-link">整理我的采购需求 <ArrowRight :size="17"/></a>
          </div>
        </div>
      </section>

      <FieldGuide v-model="guideChapter" @pick="useGuideSpec"/>
      <BeijingMap @inquire="useDeliveryDistrict" />

      <GulfMarket @inquire="choosePlace({ name: '海湾采购', ids: [] })" />
      <section id="about" class="section about">
        <div class="wrap about-layout" data-reveal>
          <div><p class="eyebrow">关于海盛鼎铭</p><h2>做了二十多年纸品生意，<br>从用纸的地方说起。</h2></div>
          <div><h3>{{ company.name }}</h3><p>我们家做纸品生意已有二十多年。过去打交道的，有酒店和度假村，也有学校、机关单位、饭店和购物中心。</p><p>同样是用纸，客房看入住间数，餐厅看餐位，商场还得逐层核对纸架。现在，我们把这些选纸时要问的问题搬到了网上。你可以从自己熟悉的场景出发，把需要的纸、用量和收货要求放在一张清单里。</p><p>公司总部位于{{ company.location }}。</p><a class="button outline" :href="city ? '#city-places' : '/city/'">走进纸城，按场景选纸 →</a></div>
        </div>
      </section>

    </template>
    <PropertyRoute v-else-if="propertyPage" :selected="selected" @choose="id => choosePlace({ name: property.name, ids: [id] })" />

    <template v-if="home || propertyPage">
      <section id="inquiry" class="section inquiry">
        <div class="wrap inquiry-layout">
          <div><p class="eyebrow">采购询价</p><h2>整理您的采购清单</h2><p>选择品类，补充用量和选型要求。<br>留下回复方式，即可提交询价，也可复制清单。</p></div>
          <form class="inquiry-form" @submit.prevent="submitInquiry" @input="copyStatus = ''">
            <fieldset><legend>采购品类{{ selected.length ? " · 已选 " + selected.length + " 种" : "" }}</legend><div class="options">
              <label v-for="item in products" :key="item.id"><input v-model="selected" type="checkbox" :value="item.id"><span>{{ item.name }}</span></label>
            </div></fieldset>
            <div class="field-grid"><label>使用场景<select v-model="useCase"><option value="">请选择</option><option v-for="item in scenes" :key="item.name">{{ item.name }}</option><option v-for="p in city ? places.filter(p => !scenes.some(s => s.name === p.name)) : []" :key="p.name">{{ p.name }}</option><option v-if="home">海湾采购</option><option>其他</option></select></label><label>{{ useCase === '海湾采购' ? '收货目的地' : '收货区域' }}<input v-model="districtName" maxlength="100" :placeholder="useCase === '海湾采购' ? '例如：阿曼马斯喀特' : '例如：北京通州'"></label></div>
            <div v-for="p in selectedProducts" :key="p.id" class="field-grid"><label>{{ p.name }}用量<input v-model="amounts[p.id]" maxlength="100" placeholder="例如：每月 20 箱"></label><label>{{ p.name }}规格<input v-model="specs[p.id]" maxlength="200" placeholder="例如：纸架尺寸"></label></div>
            <div class="field-grid"><label>{{ useCase === '家庭' ? '家庭联系人称呼' : '单位名称' }}<input required v-model.trim="buyer" maxlength="120" autocomplete="organization"></label><label>回复方式<input required v-model.trim="contact" maxlength="160" placeholder="电话或邮箱"></label></div>
            <label>规格或其他要求<textarea v-model="notes" rows="3" maxlength="500" :placeholder="useCase === '海湾采购' ? '例如：标签语言、每箱包数、期望交付时间' : '例如：A 座 6 箱，送地下一层保洁库；B 座 4 箱，送物业前台'"></textarea></label>
            <label v-if="listText">清单预览<textarea ref="checklist" :value="listText" rows="5" readonly></textarea></label>
            <div class="form-actions"><button class="button primary" type="submit" :disabled="!listText || busy">{{ busy ? '提交中…' : '提交询价' }}</button><button class="button" type="button" @click="copyList" :disabled="!listText"><Copy :size="17"/> 复制采购清单</button><p role="status">{{ copyStatus }}</p></div>
          </form>
        </div>
      </section>
    </template>

    <section v-else-if="product" class="section detail">
      <div class="wrap">
        <a class="text-link back" href="/#products"><ArrowLeft :size="17"/> 返回产品中心</a>
        <div class="detail-grid">
          <div class="product-photo" :style="{ '--product-photo': 'paper-' + product.id }"><img :src="'/images/' + product.id + '.webp'" :alt="product.name + '示意图'" width="384" height="512"><span>品类示意</span></div>
          <div><p class="eyebrow">{{ product.category }}</p><h1>{{ product.name }}</h1><p>{{ product.intro }}</p>
            <h2><ClipboardList :size="22"/> 采购时建议核对</h2><ul><li v-for="item in product.checks.split('、')" :key="item"><Check :size="16"/> {{ item }}</li></ul>
            <p class="muted">具体规格、包装与报价待确认。</p>
            <h2>常见使用场景</h2>
            <p>{{ scenes.filter(item => item.ids.includes(product.id)).map(item => item.name).join(' · ') }}</p>
            <PaperCompare :first="product" :selected="selected" inquiry="/#inquiry" @toggle="toggleProduct"/>
            <a class="button primary" :href="'/?product=' + product.id + '#inquiry'"><Plus :size="18"/> 加入采购清单</a>
          </div>
        </div>
      </div>
    </section>
    <section v-else class="section wrap"><h1>页面未找到</h1><a class="text-link" href="/">返回首页 <ArrowRight :size="16"/></a></section>
  </main>
  <footer class="footer"><div class="wrap footer-inner">
    <div><a href="/" class="brand"><img src="/brand.svg" width="40" height="40" alt=""><span>{{ company.name }}</span></a><p>总部位于{{ company.location }}</p></div>
    <div class="footer-contact"><strong>联系方式</strong><a v-if="company.phone" :href="'tel:' + company.phone">{{ company.phone }}</a><a v-if="company.email" :href="'mailto:' + company.email">{{ company.email }}</a><p v-if="!company.phone && !company.email">电话及邮箱待公布</p></div>
    <a class="button outline" :href="(propertyPage ? '' : '/') + '#inquiry'">采购询价 <ArrowRight :size="16"/></a>
  </div></footer>
</template>
