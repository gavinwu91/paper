<script setup lang="ts">
import { ElButton } from 'element-plus'
import { onMounted, ref } from 'vue'
import { storeToRefs } from 'pinia'
import { ApiError, api, dateTime, errorText, money, orderNumber } from './api'
import type { OrderDetail, OrderKind, Partner, Product, StockOrder } from './api'
import { useReferenceStore } from './referenceStore'

const props = defineProps<{ kind: OrderKind }>()
const sale = props.kind === 'SALE'
const heading = sale ? '销售出库' : '采购入库'
const partnerLabel = sale ? '客户' : '供应商'
const partnerKind = sale ? 'CUSTOMER' : 'SUPPLIER'
const history = ref<StockOrder[]>([])
const loading = ref(false)
const historyError = ref('')
const more = ref(false)
const detail = ref<OrderDetail>()
const detailError = ref('')
const detailBusy = ref(false)
const confirmVoid = ref(false)
const notice = ref('')

const reference = useReferenceStore()
const { entities, warehouses } = storeToRefs(reference)
const partners = ref<Partner[]>([])
const products = ref<Product[]>([])
const editor = ref(false)
const loadingEditor = ref(false)
const editorError = ref('')
const saving = ref(false)

let lineKey = 0
const newLine = () => ({ key: ++lineKey, productId: 0, unit: 'BASE' as 'BASE' | 'CASE', quantity: 1, price: '' })
const newDraft = () => ({ entityCode: '', partnerId: 0, note: '', lines: [newLine()] })
const draft = ref(newDraft())
let submitted: object | undefined
const uncertain = ref(false)
const productById = (id: number) => products.value.find((row) => row.id === id)

function fillPurchasePrice(line: ReturnType<typeof newLine>) {
  if (sale) return
  const product = productById(line.productId)
  line.price = ''
  if (!product || product.defaultPurchasePrice == null) return
  const unitCount = line.unit === 'CASE' ? product.caseUnits : 1
  const cents = Math.round(product.defaultPurchasePrice * 100) * unitCount
  if (cents <= 999_999_999_999) line.price = (cents / 100).toFixed(2)
}

function selectProduct(line: ReturnType<typeof newLine>) {
  line.unit = 'BASE'
  fillPurchasePrice(line)
}

async function loadHistory(older = false) {
  loading.value = true
  historyError.value = ''
  try {
    const cursor = older ? '&beforeId=' + history.value.at(-1)?.id : ''
    const page = await api<StockOrder[]>('/stock-orders?kind=' + props.kind + cursor)
    history.value = older ? [...history.value, ...page] : page
    more.value = page.length === 100
  } catch (err) {
    historyError.value = errorText(err)
  } finally {
    loading.value = false
  }
}

async function startOrder() {
  if (uncertain.value) return
  editor.value = true
  notice.value = ''
  editorError.value = ''
  loadingEditor.value = true
  draft.value = newDraft()
  try {
    const [loadedPartners, loadedProducts] = await Promise.all([
      api<Partner[]>('/partners?kind=' + partnerKind), api<Product[]>('/products'),
      reference.load(),
    ])
    partners.value = loadedPartners.filter((row) => row.active)
    products.value = loadedProducts.filter((row) => row.active)
  } catch (err) {
    editor.value = false
    historyError.value = errorText(err)
  } finally {
    loadingEditor.value = false
  }
}

function uuid() {
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6] & 15) | 64
  bytes[8] = (bytes[8] & 63) | 128
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
  return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join('-')
}

async function save() {
  if (saving.value) return
  saving.value = true
  editorError.value = ''
  try {
    if (!submitted) {
      const { entityCode, partnerId, note, lines } = draft.value
      submitted = {
        requestId: uuid(), kind: props.kind, entityCode, warehouse: 'SHARED', partnerId, note,
        lines: lines.map(({ productId, unit, quantity, price }) => ({ productId, unit, quantity, unitPrice: Number(price) })),
      }
    }
    const result = await api<OrderDetail>('/stock-orders', 'POST', submitted)
    submitted = undefined
    uncertain.value = false
    editor.value = false
    detail.value = result
    detailError.value = ''
    confirmVoid.value = false
    notice.value = orderNumber(result.order) + ' 已保存。'
    await loadHistory()
  } catch (err) {
    uncertain.value = !(err instanceof ApiError && err.status >= 400 && err.status < 500)
    if (!uncertain.value) submitted = undefined
    editorError.value = uncertain.value ? '暂时无法确认保存结果。重试会提交同一张单据。' : errorText(err)
  } finally {
    saving.value = false
  }
}

async function showDetail(id: number) {
  detailBusy.value = true
  detailError.value = ''
  confirmVoid.value = false
  try {
    detail.value = await api<OrderDetail>('/stock-orders/' + id)
  } catch (err) {
    detailError.value = errorText(err)
  } finally {
    detailBusy.value = false
  }
}

async function voidOrder() {
  if (!detail.value || detailBusy.value) return
  detailBusy.value = true
  detailError.value = ''
  try {
    detail.value = await api<OrderDetail>('/stock-orders/' + detail.value.order.id + '/void', 'POST')
    confirmVoid.value = false
    notice.value = orderNumber(detail.value.order) + ' 已作废，库存已冲回。'
    await loadHistory()
  } catch (err) {
    detailError.value = errorText(err)
  } finally {
    detailBusy.value = false
  }
}

onMounted(() => {
  void loadHistory()
  void reference.load().catch(() => { /* History can render without the warehouse labels. */ })
})
</script>

<template>
  <header class="page-heading"><h1>{{ heading }}</h1><ElButton type="primary" :disabled="editor" @click="startOrder">新建{{ heading }}单</ElButton></header>
  <p v-if="notice" class="notice" role="status">{{ notice }}</p>
  <section v-if="editor" class="panel editor" aria-labelledby="order-editor">
    <h2 id="order-editor">新建{{ heading }}单</h2>
    <p v-if="loadingEditor" role="status">正在读取基础资料…</p>
    <template v-else>
      <p v-if="!partners.length || !products.length" class="notice">请先建立并启用至少一个{{ partnerLabel }}和一个商品。</p>
      <form @submit.prevent="save">
        <fieldset :disabled="saving || uncertain">
          <div class="form-grid">
            <label>开单主体
              <select v-model="draft.entityCode" required>
                <option value="" disabled>选择公司抬头</option>
                <option v-for="entity in entities" :key="entity.code" :value="entity.code">{{ entity.name }}</option>
              </select>
            </label>
            <label>库存账<input value="共用库存" readonly /></label>
            <label>{{ partnerLabel }}
              <select v-model="draft.partnerId" required>
                <option :value="0" disabled>请选择{{ partnerLabel }}</option>
                <option v-for="partner in partners" :key="partner.id" :value="partner.id">{{ partner.name }}</option>
              </select>
            </label>
            <label>备注<input v-model="draft.note" maxlength="255" /></label>
          </div>
          <div class="table-wrap order-lines">
            <table>
              <thead><tr><th>商品</th><th>单位</th><th>数量</th><th>单价（元）</th><th>操作</th></tr></thead>
              <tbody><tr v-for="(line, index) in draft.lines" :key="line.key">
                <td><select v-model="line.productId" :aria-label="'第 ' + (index + 1) + ' 行商品'" required @change="selectProduct(line)">
                  <option :value="0" disabled>请选择商品</option>
                  <option v-for="product in products" :key="product.id" :value="product.id">{{ product.sku }} · {{ product.name }}{{ product.spec ? ' · ' + product.spec : '' }}</option>
                </select></td>
                <td><select v-model="line.unit" :aria-label="'第 ' + (index + 1) + ' 行单位'" @change="fillPurchasePrice(line)">
                  <option value="BASE">{{ productById(line.productId)?.baseUnit || '基本单位' }}</option>
                  <option v-if="productById(line.productId)?.caseUnits" value="CASE">箱（{{ productById(line.productId)?.caseUnits }}{{ productById(line.productId)?.baseUnit }}）</option>
                </select></td>
                <td><input v-model.number="line.quantity" :aria-label="'第 ' + (index + 1) + ' 行数量'" type="number" min="1" max="1000000" required /></td>
                <td><input v-model.trim="line.price" :aria-label="'第 ' + (index + 1) + ' 行单价'" inputmode="decimal" pattern="[0-9]{1,10}([.][0-9]{1,2})?" required /></td>
                <td><ElButton link type="primary" :disabled="draft.lines.length === 1" :aria-label="'移除第 ' + (index + 1) + ' 行'" @click="draft.lines.splice(index, 1)">移除</ElButton></td>
              </tr></tbody>
            </table>
          </div>
          <ElButton :disabled="draft.lines.length >= 100" @click="draft.lines.push(newLine())">添加商品</ElButton>
        </fieldset>
        <p v-if="editorError" class="error" role="alert">{{ editorError }}</p>
        <div class="actions">
          <ElButton :disabled="saving || uncertain" @click="editor = false">取消</ElButton>
          <ElButton type="primary" :disabled="saving || !partners.length || !products.length" native-type="submit">{{ saving ? '保存中…' : uncertain ? '重试保存' : '保存并过账' }}</ElButton>
        </div>
      </form>
    </template>
  </section>
  <p v-if="detailError && !detail" class="error" role="alert">{{ detailError }}</p>
  <section v-if="detail" class="panel editor" aria-labelledby="order-detail">
    <div class="section-heading">
      <h2 id="order-detail">单据 {{ orderNumber(detail.order) }}</h2>
      <ElButton :disabled="detailBusy" @click="detail = undefined">关闭详情</ElButton>
    </div>
    <dl class="detail-grid">
      <div><dt>开单主体</dt><dd>{{ detail.order.entityName }}</dd></div>
      <div><dt>{{ partnerLabel }}</dt><dd>{{ detail.order.partnerName }}</dd></div>
      <div><dt>库存账</dt><dd>{{ warehouses.find((row) => row.code === detail?.order.warehouse)?.label || detail.order.warehouse }}</dd></div>
      <div><dt>开单时间</dt><dd>{{ dateTime(detail.order.createdAt) }}</dd></div>
      <div><dt>状态</dt><dd>{{ detail.order.voidedAt ? '已作废 · ' + dateTime(detail.order.voidedAt) : '已过账' }}</dd></div>
      <div v-if="detail.order.note"><dt>备注</dt><dd>{{ detail.order.note }}</dd></div>
    </dl>
    <div class="table-wrap detail-lines"><table>
      <thead><tr><th>商品</th><th>规格</th><th class="numeric">数量</th><th class="numeric">折合库存数量</th><th class="numeric">单价（元）</th></tr></thead>
      <tbody><tr v-for="(line, index) in detail.lines" :key="index">
        <td>{{ line.name }} <small>{{ line.sku }}</small></td><td>{{ line.spec || '—' }}</td>
        <td class="numeric">{{ line.quantity }} {{ line.unitLabel }}</td><td class="numeric">{{ line.baseQuantity }} {{ line.baseUnit }}</td>
        <td class="numeric">{{ money(line.unitPrice) }}</td>
      </tr></tbody>
      <tfoot><tr><th colspan="4">合计</th><td class="numeric">¥{{ money(detail.order.total) }}</td></tr></tfoot>
    </table></div>
    <p v-if="detailError" class="error" role="alert">{{ detailError }}</p>
    <div v-if="!detail.order.voidedAt" class="actions">
      <template v-if="confirmVoid">
        <span>作废将冲回这张单据的库存变动。</span>
        <ElButton :disabled="detailBusy" @click="confirmVoid = false">取消</ElButton>
        <ElButton type="danger" :disabled="detailBusy" @click="voidOrder">确认作废</ElButton>
      </template>
      <ElButton v-else :disabled="detailBusy" @click="confirmVoid = true">作废单据</ElButton>
    </div>
  </section>
  <section class="panel">
    <div class="toolbar"><ElButton :disabled="loading" @click="loadHistory()">刷新单据</ElButton></div>
    <p v-if="historyError" class="feedback error" role="alert">{{ historyError }}</p>
    <p v-else-if="loading && !history.length" class="feedback" role="status">正在读取单据…</p>
    <p v-else-if="!history.length" class="feedback">还没有{{ heading }}单。</p>
    <div v-if="history.length" class="table-wrap"><table>
      <thead><tr><th>单号</th><th>开单时间</th><th>开单主体</th><th>{{ partnerLabel }}</th><th class="numeric">金额（元）</th><th>状态</th></tr></thead>
      <tbody><tr v-for="order in history" :key="order.id">
        <td><ElButton link type="primary" :disabled="detailBusy" @click="showDetail(order.id)">{{ orderNumber(order) }}</ElButton></td>
        <td>{{ dateTime(order.createdAt) }}</td><td>{{ order.entityName }}</td><td>{{ order.partnerName }}</td>
        <td class="numeric">{{ money(order.total) }}</td><td>{{ order.voidedAt ? '已作废' : '已过账' }}</td>
      </tr></tbody>
    </table></div>
    <div v-if="more" class="toolbar"><ElButton :disabled="loading" @click="loadHistory(true)">加载更早的单据</ElButton></div>
  </section>
</template>
