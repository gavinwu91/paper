<script setup lang="ts">
import { ElButton, ElInput } from 'element-plus'
import { computed, onMounted, ref } from 'vue'
import { api, errorText, money, type CatalogType, type Partner, type Product } from './api'

const props = defineProps<{ type: CatalogType }>()
const productsPage = props.type === 'products'
const name = { customers: '客户', suppliers: '供应商', products: '商品' }[props.type]
const kind = props.type === 'customers' ? 'CUSTOMER' : 'SUPPLIER'

function path(id?: number) {
  const suffix = id === undefined ? '' : '/' + id
  return productsPage ? '/products' + suffix : '/partners' + suffix + '?kind=' + kind
}

const products = ref<Product[]>([])
const partners = ref<Partner[]>([])
const loading = ref(true)
const saving = ref(false)
const error = ref('')
const formError = ref('')
const search = ref('')
const editor = ref(false)
const editId = ref<number>()
const notice = ref('')
const emptyForm = () => ({
  name: '', contact: '', phone: '', address: '', sku: '', spec: '', baseUnit: '包', caseUnits: 0,
  active: true, defaultPurchasePrice: '',
})
const form = ref(emptyForm())

const matches = (values: string[]) => values.some((value) => value.toLowerCase().includes(search.value.trim().toLowerCase()))
const shownProducts = computed(() => products.value.filter((row) => matches([row.name, row.sku, row.spec])))
const shownPartners = computed(() => partners.value.filter((row) => matches([row.name, row.contact, row.phone, row.address])))

async function load() {
  loading.value = true
  error.value = ''
  try {
    if (productsPage) products.value = await api<Product[]>(path())
    else partners.value = await api<Partner[]>(path())
  } catch (err) {
    error.value = errorText(err)
  } finally {
    loading.value = false
  }
}

function edit(row?: Product | Partner) {
  editId.value = row?.id
  const price = row && 'defaultPurchasePrice' in row ? row.defaultPurchasePrice : null
  form.value = { ...emptyForm(), ...row, defaultPurchasePrice: price == null ? '' : price.toFixed(2) }
  editor.value = true
  formError.value = ''
  notice.value = ''
}

async function save() {
  saving.value = true
  formError.value = ''
  const { name: title, active, sku, spec, baseUnit, caseUnits, defaultPurchasePrice, contact, phone, address } = form.value
  const body = productsPage ? { name: title, active, sku, spec, baseUnit, caseUnits, defaultPurchasePrice } : { name: title, active, contact, phone, address }
  try {
    await api(path(editId.value), editId.value === undefined ? 'POST' : 'PUT', body)
    editor.value = false
    notice.value = name + '已保存。'
    await load()
  } catch (err) {
    formError.value = errorText(err)
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <header class="page-heading"><h1>{{ name }}档案</h1><ElButton type="primary" @click="edit()">新增{{ name }}</ElButton></header>
  <p v-if="notice" class="notice" role="status">{{ notice }}</p>
  <section v-if="editor" class="panel editor" aria-labelledby="catalog-editor">
    <h2 id="catalog-editor">{{ editId === undefined ? '新增' : '编辑' }}{{ name }}</h2>
    <form @submit.prevent="save">
      <fieldset :disabled="saving">
        <div class="form-grid">
          <label>{{ name }}名称<input v-model="form.name" maxlength="120" required /></label>
          <template v-if="productsPage">
            <label>商品编码<input v-model="form.sku" maxlength="48" required /></label>
            <label>规格<input v-model="form.spec" maxlength="120" placeholder="例如 200 抽" /></label>
            <label>基本单位<input v-model="form.baseUnit" maxlength="12" required /></label>
            <label>每箱基本单位数<input v-model.number="form.caseUnits" type="number" min="0" max="1000000" required /><small>填 0 表示只按基本单位开单</small></label>
            <label>默认进货价（元）
              <input v-model.trim="form.defaultPurchasePrice" inputmode="decimal" maxlength="13" pattern="[0-9]{1,10}([.][0-9]{1,2})?" aria-describedby="purchase-price-help" />
              <small id="purchase-price-help">每{{ form.baseUnit.trim() || '基本单位' }}的价格，可留空。采购单可修改实际单价。</small>
            </label>
          </template>
          <template v-else>
            <label>联系人<input v-model="form.contact" maxlength="80" /></label>
            <label>联系电话<input v-model="form.phone" type="tel" maxlength="40" /></label>
            <label>地址<input v-model="form.address" maxlength="255" /></label>
          </template>
          <label>状态<select v-model="form.active"><option :value="true">启用</option><option :value="false">停用</option></select></label>
        </div>
        <p v-if="formError" class="error" role="alert">{{ formError }}</p>
        <div class="actions"><ElButton @click="editor = false">取消</ElButton><ElButton type="primary" native-type="submit">{{ saving ? '保存中…' : '保存' }}</ElButton></div>
      </fieldset>
    </form>
  </section>
  <section class="panel">
    <div class="toolbar">
      <ElInput v-model="search" type="search" :aria-label="'搜索' + name" :placeholder="productsPage ? '搜索编码、名称或规格' : '搜索名称、联系人、电话或地址'" clearable class="search-field" />
      <ElButton :disabled="loading" @click="load">刷新</ElButton>
    </div>
    <p v-if="loading" class="feedback" role="status">正在读取{{ name }}…</p>
    <p v-else-if="error" class="feedback error" role="alert">{{ error }}</p>
    <p v-else-if="productsPage ? !shownProducts.length : !shownPartners.length" class="feedback">
      {{ search.trim() ? '没有符合搜索条件的记录。' : '还没有' + name + '。' }}
    </p>
    <div v-else class="table-wrap">
      <table v-if="productsPage">
        <thead><tr><th>编码</th><th>商品</th><th>规格</th><th>单位及箱规</th><th class="numeric">默认进货价</th><th>状态</th><th>操作</th></tr></thead>
        <tbody><tr v-for="row in shownProducts" :key="row.id">
          <td>{{ row.sku }}</td><td>{{ row.name }}</td><td>{{ row.spec || '—' }}</td>
          <td>{{ row.baseUnit }}<span v-if="row.caseUnits"> · {{ row.caseUnits }}{{ row.baseUnit }}/箱</span></td>
          <td class="numeric">{{ row.defaultPurchasePrice == null ? '—' : '¥' + money(row.defaultPurchasePrice) + '/' + row.baseUnit }}</td>
          <td>{{ row.active ? '启用' : '停用' }}</td><td><ElButton link type="primary" :aria-label="'编辑 ' + row.name" @click="edit(row)">编辑</ElButton></td>
        </tr></tbody>
      </table>
      <table v-else>
        <thead><tr><th>名称</th><th>联系人</th><th>电话</th><th>地址</th><th>状态</th><th>操作</th></tr></thead>
        <tbody><tr v-for="row in shownPartners" :key="row.id">
          <td>{{ row.name }}</td><td>{{ row.contact || '—' }}</td><td>{{ row.phone || '—' }}</td><td>{{ row.address || '—' }}</td>
          <td>{{ row.active ? '启用' : '停用' }}</td><td><ElButton link type="primary" :aria-label="'编辑 ' + row.name" @click="edit(row)">编辑</ElButton></td>
        </tr></tbody>
      </table>
    </div>
  </section>
</template>
