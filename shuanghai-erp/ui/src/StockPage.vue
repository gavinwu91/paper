<script setup lang="ts">
import { ElButton, ElInput } from 'element-plus'
import { computed, nextTick, onMounted, ref } from 'vue'
import { storeToRefs } from 'pinia'
import { api, dateTime, errorText, orderNumber, type Stock, type StockMovement, type WarehouseCode } from './api'
import { useReferenceStore } from './referenceStore'

const reference = useReferenceStore()
const { entities, warehouses } = storeToRefs(reference)
const warehouse = ref<WarehouseCode>('SHARED')
const rows = ref<Stock[]>([])
const search = ref('')
const loading = ref(false)
const error = ref('')
const selected = ref<Stock>()
const movementHeading = ref<HTMLHeadingElement>()
const movementRows = ref<StockMovement[]>([])
const movementError = ref('')
const movementLoading = ref(false)
const hasOlder = ref(false)
let movementRequest = 0
const shown = computed(() => {
  const query = search.value.trim().toLowerCase()
  return rows.value.filter((row) => [row.sku, row.name, row.spec].some((value) => value.toLowerCase().includes(query)))
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [stock] = await Promise.all([
      api<Stock[]>('/stock?warehouse=' + warehouse.value),
      reference.load(),
    ])
    rows.value = stock
  } catch (err) {
    error.value = errorText(err)
  } finally {
    loading.value = false
  }
}

function closeMovements() {
  movementRequest++
  selected.value = undefined
  movementRows.value = []
  movementError.value = ''
  movementLoading.value = false
  hasOlder.value = false
}

async function loadMovements(older = false) {
  if (!selected.value) return
  const request = ++movementRequest
  const product = selected.value
  const cursor = older ? '&beforeId=' + movementRows.value.at(-1)?.orderId : ''
  movementLoading.value = true
  movementError.value = ''
  try {
    const page = await api<StockMovement[]>(`/stock/movements?warehouse=${warehouse.value}&productId=${product.productId}${cursor}`)
    if (request !== movementRequest) return
    movementRows.value = older ? [...movementRows.value, ...page] : page
    hasOlder.value = page.length === 100
  } catch (err) {
    if (request === movementRequest) movementError.value = errorText(err)
  } finally {
    if (request === movementRequest) movementLoading.value = false
  }
}

async function openMovements(row: Stock) {
  closeMovements()
  selected.value = row
  void loadMovements()
  await nextTick()
  movementHeading.value?.focus()
}

async function changeWarehouse() {
  closeMovements()
  await load()
}

async function refresh() {
  await Promise.all([load(), loadMovements()])
}

function signedQuantity(quantity: number) {
  return (quantity > 0 ? '+' : '') + quantity.toLocaleString('zh-CN')
}

onMounted(load)
</script>

<template>
  <header class="page-heading"><h1>库存查询</h1></header>
  <section class="panel">
    <div class="toolbar">
      <label class="inline-label">库存账
        <select v-model="warehouse" :disabled="loading" @change="changeWarehouse">
          <option v-for="option in warehouses" :key="option.code" :value="option.code">{{ option.label }}</option>
        </select>
      </label>
      <ElInput v-model="search" type="search" aria-label="搜索库存商品" placeholder="搜索编码、名称或规格" clearable class="search-field" />
      <ElButton :disabled="loading || movementLoading" @click="refresh">刷新</ElButton>
    </div>
    <p v-if="!loading && !error" class="toolbar stock-caption">
      {{ warehouse === 'SHARED' ? '两家公司共用这份库存余额。' : '此处查看历史专属库存账。' }}
      出货量按开单主体累计，已作废的销售单已扣除。
    </p>
    <p v-if="loading" class="feedback" role="status">正在读取库存…</p>
    <p v-else-if="error" class="feedback error" role="alert">{{ error }}</p>
    <p v-else-if="!shown.length" class="feedback">没有符合条件的库存记录。</p>
    <div v-else class="table-wrap">
      <table>
        <thead>
          <tr>
            <th scope="col">编码</th><th scope="col">商品</th><th scope="col">规格</th>
            <th scope="col" class="numeric">{{ warehouse === 'SHARED' ? '共用库存剩余' : '现存数量' }}</th>
            <th scope="col">整箱换算</th>
            <th v-for="entity in entities" :key="entity.code" scope="col" class="numeric">{{ entity.name }}出货</th>
            <th scope="col">库存变动</th>
          </tr>
        </thead>
        <tbody><tr v-for="row in shown" :key="row.productId">
          <td>{{ row.sku }}</td><td>{{ row.name }}</td><td>{{ row.spec || '—' }}</td>
          <td class="numeric">{{ row.quantity.toLocaleString('zh-CN') }} {{ row.baseUnit }}</td>
          <td><template v-if="row.caseUnits">{{ Math.floor(row.quantity / row.caseUnits) }} 箱 {{ row.quantity % row.caseUnits }} {{ row.baseUnit }}</template><template v-else>—</template></td>
          <td v-for="entity in entities" :key="entity.code" class="numeric">{{ (row.shippedByEntity[entity.code] ?? 0).toLocaleString('zh-CN') }} {{ row.baseUnit }}</td>
          <td><ElButton link type="primary" :aria-label="'查看 ' + row.sku + ' ' + row.name + ' 的库存变动'" @click="openMovements(row)">查看变动</ElButton></td>
        </tr></tbody>
      </table>
    </div>
  </section>
  <section v-if="selected" class="panel editor" aria-labelledby="movement-heading">
    <div class="section-heading">
      <h2 id="movement-heading" ref="movementHeading" tabindex="-1">{{ selected.name }}（{{ selected.sku }}）的库存变动</h2>
      <ElButton @click="closeMovements">关闭变动明细</ElButton>
    </div>
    <p v-if="movementError" class="error" role="alert">{{ movementError }}</p>
    <p v-else-if="movementLoading && !movementRows.length" role="status">正在读取库存变动…</p>
    <p v-else-if="!movementRows.length">这个商品在当前库存账暂无单据变动。</p>
    <div v-if="movementRows.length" class="table-wrap">
      <table>
        <thead><tr><th>单号</th><th>开单主体</th><th>往来单位</th><th>开单时间</th><th class="numeric">过账变动</th><th class="numeric">作废冲回</th><th>作废时间</th></tr></thead>
        <tbody>
          <tr v-for="movement in movementRows" :key="movement.orderId">
            <td>{{ orderNumber({ kind: movement.kind, id: movement.orderId }) }}</td>
            <td>{{ movement.entityName }}</td><td>{{ movement.partnerName }}</td><td>{{ dateTime(movement.createdAt) }}</td>
            <td class="numeric">{{ signedQuantity(movement.quantityChange) }} {{ movement.baseUnit }}</td>
            <td class="numeric">{{ movement.voidedAt ? signedQuantity(-movement.quantityChange) + ' ' + movement.baseUnit : '—' }}</td>
            <td>{{ movement.voidedAt ? dateTime(movement.voidedAt) : '—' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div v-if="hasOlder || movementError" class="actions">
      <ElButton :disabled="movementLoading" @click="loadMovements(hasOlder)">{{ hasOlder ? '加载更早的单据' : '重新读取' }}</ElButton>
    </div>
  </section>
</template>
