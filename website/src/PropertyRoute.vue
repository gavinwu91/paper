<script setup>
import { computed, shallowRef } from 'vue'
import { ArrowRight, Building2, ClipboardList, Package, Plus } from 'lucide-vue-next'
import { products, productPath } from './catalog.js'

defineProps({ selected: { type: Array, required: true } })
defineEmits(['choose'])

const stops = [
  { name: '公共洗手间', icon: Building2, title: '先看纸架，再选纸', text: '拍下纸架和旧包装。大盘纸核对卷径、卷宽和纸芯内径，擦手纸核对折后尺寸和纸盒开口。', ids: ['jumbo-roll', 'hand-towels'] },
  { name: '前台与会议室', icon: ClipboardList, title: '抽纸换盒也要量尺寸', text: '记录盒内净尺寸和出纸口，再看原包装写的尺寸、抽数和层数。前台和会议室可以分开记录领用量。', ids: ['facial-tissues'] },
  { name: '保洁库', icon: Package, title: '把各楼的用量汇到一张单', text: '分开登记整箱和拆零库存。多栋楼一起采购时，按楼栋注明箱数、收货位置和交接时段。', ids: ['jumbo-roll', 'hand-towels', 'facial-tissues'] },
]
const active = shallowRef(stops[0])
const choices = computed(() => active.value.ids.map(id => products.find(product => product.id === id)))
</script>

<template>
  <section class="property" aria-labelledby="property-title">
    <div class="property-hero">
      <div class="wrap property-intro">
        <p class="eyebrow">海盛鼎铭 · 北京楼宇物业</p>
        <h1 id="property-title">一栋楼的用纸，<br>从现场选起。</h1>
        <p>从公区洗手间到保洁库，按纸架、用量和收货点整理一张采购清单。</p>
        <a class="button primary" href="#property-stops">开始巡楼 <ArrowRight :size="18" /></a>
      </div>
    </div>
    <div data-reveal id="property-stops" class="wrap section property-workbench">
      <div class="property-floor" role="group" aria-label="选择楼宇用纸点位">
        <button v-for="stop in stops" :key="stop.name" type="button" :aria-pressed="active === stop" @click="active = stop">
          <component :is="stop.icon" :size="21" /> {{ stop.name }}
        </button>
      </div>
      <article class="property-stop">
        <div aria-live="polite">
          <p class="eyebrow">{{ active.name }}</p>
          <h2 :key="active.name">{{ active.title }}</h2>
          <p>{{ active.text }}</p>
        </div>
        <ul :key="active.name" class="property-products">
          <li v-for="item in choices" :key="item.id">
            <a :href="productPath(item.id)"><img :src="'/images/' + item.id + '.webp'" alt="" width="64" height="64" loading="lazy">{{ item.name }}</a>
            <button class="button" type="button" :disabled="selected.includes(item.id)" @click="$emit('choose', item.id)">
              <Plus v-if="!selected.includes(item.id)" :size="16" />{{ selected.includes(item.id) ? '已加入' : '加入清单' }}
            </button>
          </li>
        </ul>
        <a class="button primary" href="#inquiry">查看采购清单{{ selected.length ? '（' + selected.length + '）' : '' }} <ArrowRight :size="18" /></a>
      </article>
    </div>
  </section>
</template>

<style scoped>
.property { background: #edf5ff; }
.property-hero { background: linear-gradient(90deg,#04152dfc,#04152de0 33%,#04152d26), url('/images/paper-district.webp') center 47% / cover; color: white; }
.property-intro { padding-block: clamp(70px, 10vw, 150px); }
.property-intro h1 { font-size: clamp(2.7rem, 7vw, 6rem); }
.property-intro p { color: #cfe5ff; margin-bottom: 18px; }
.property-intro h1 + p { margin-block: 24px; }
.property-workbench { display: grid; grid-template-columns: minmax(175px, 1fr) minmax(0, 3fr); gap: 16px; }
.property-floor { display: grid; align-content: start; gap: 8px; }
.property-floor button { display: flex; align-items: center; gap: 10px; min-height: 52px; padding: 10px 14px; color: #173b68; background: #fff; border: 1px solid var(--line); border-radius: 8px; text-align: left; }
.property-floor button[aria-pressed=true] { background: #114aa6; border-color: #114aa6; color: white; }
.property-stop { padding: clamp(18px, 4vw, 50px); background: #fff; border-radius: 12px; border: 1px solid var(--line); }
.property-stop h2 { margin-bottom: 12px; }
.property-products { display: grid; gap: 8px; list-style: none; padding: 0; margin: 24px 0; }
.property-products li { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 8px; background: #f0f6ff; }
.property-products a { display: flex; align-items: center; gap: 10px; font-weight: 700; }
.property-products img { width: 54px; height: 54px; object-fit: cover; }
.property-products button { color: #124caf; background: #fff; border-color: #b3cefa; padding-inline: 12px; }
.property-products button:disabled { color: #405978; cursor: default; }
@media (max-width: 680px) { .property-workbench { grid-template-columns: 1fr; } .property-floor { grid-template-columns: repeat(3, minmax(0,1fr)); } .property-floor button { flex-direction: column; text-align: center; } }
</style>
