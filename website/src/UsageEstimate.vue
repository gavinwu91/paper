<script setup>
import { computed, ref } from 'vue'
import { products } from './catalog.js'

const props = defineProps({ place: { type: Object, required: true } })
const emit = defineEmits(['estimate'])
const locations = { 酒店:'客房', 家庭:'家庭', 小饭店:'门店', 学校:'楼层', 购物中心:'楼层', 机关单位:'楼层', 度假村:'客房楼', 楼宇物业:'保洁补给点' }
const point = locations[props.place.name]
const product = ref(props.place.ids[0])
const units = { 'jumbo-roll':'卷','toilet-roll':'卷','kitchen-towels':'卷' }
const unit = computed(() => units[product.value] || '包')
const count = ref('')
const weekly = ref('')
const weeks = ref(4)
const productName = computed(() => products.find(p => p.id === product.value)?.name)
const total = computed(() => {
  if (!Number.isInteger(count.value) || count.value < 1 || count.value > 100000 ||
      !Number.isFinite(weekly.value) || weekly.value <= 0 || weekly.value > 100000 ||
      !Number.isInteger(weeks.value) || weeks.value < 1 || weeks.value > 52) return null
  return Math.ceil(Number((count.value * weekly.value * weeks.value).toFixed(6)))
})
function applyEstimate() {
  if (total.value === null) return
  emit('estimate', {name:props.place.name, ids:[product.value]}, {id:product.value, quantity:weeks.value+'周约 '+total.value+' '+unit.value})
  location.hash = 'inquiry'
}
</script>
<template>
  <details class="estimate">
    <summary>按{{point}}估算备货量</summary>
    <form @submit.prevent="applyEstimate">
      <p>用最近一周的实际领用量估算。不同纸品、不同客流的区域可分开计算。</p>
      <div class="estimate-fields">
        <label>纸品<select v-model="product" @change="weekly=''"><option v-for="id in place.ids" :key="id" :value="id">{{products.find(p=>p.id===id)?.name}}</option></select></label>
        <label>{{point}}数量<input v-model.number="count" type="number" min="1" max="100000" step="1" required></label>
        <label>每个{{point}}每周用量（{{unit}}）<input v-model.number="weekly" type="number" min="0.01" max="100000" step="0.01" required></label>
        <label>备货周期（周）<input v-model.number="weeks" type="number" min="1" max="52" step="1" required></label>
      </div>
      <output v-if="total !== null">{{productName}} · {{weeks}} 周约需 <strong>{{total}} {{unit}}</strong></output>
      <button type="submit" class="button primary" :disabled="total === null">将估算用量填入询价单</button>
    </form>
  </details>
</template>
<style scoped>
.estimate{margin-top:22px;border-top:1px solid #496074;padding:16px 0;color:#eaf3ff}
summary{font-weight:700;cursor:pointer}
form{margin-top:14px}form p{color:#c2d1e1}.estimate-fields{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:16px 0}
label{font-size:.85rem}select,input{display:block;width:100%;min-height:42px;margin-top:4px;border:1px solid #748799;border-radius:6px;background:#16293c;color:white;padding:6px}output{display:block;margin-bottom:14px}strong{color:#ffe1ac}
</style>
