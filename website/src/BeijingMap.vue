<script setup>
import { computed, nextTick, onUnmounted, ref } from 'vue'
import { ArrowRight, ExternalLink, MapPin } from 'lucide-vue-next'
import DeliveryRoutes from './DeliveryRoutes.vue'
import { districts } from './catalog.js'

defineEmits(['inquire'])

const viewport = ref(null)
const selected = ref(districts[0].name)
const status = ref('')
const ready = ref(false)
const mapLink = computed(() => 'https://uri.amap.com/search?city=010&view=map&keyword=' + encodeURIComponent('北京市' + selected.value + '区'))
const markers = new Map()
let map
let bounds
const street = ref(false)
const revision = ref(0)
async function switchView() {
  street.value = !street.value
  if (!street.value) return
  await nextTick()
  if (!map && !status.value) await loadMap()
  else if (map) {
    map.invalidateSize()
    resetView()
  }
}
let resizeObserver

function highlight() {
  for (const [name, marker] of markers) {
    const active = name === selected.value
    marker.getElement()?.classList.toggle('is-selected', active)
    marker.setZIndexOffset(active ? 1000 : 0)
  }
}

function selectDistrict(district) {
  selected.value = district.name
  revision.value++
  if (!map) return
  highlight()
  if (!street.value) return
  map.panTo(district.position, { animate: !matchMedia('(prefers-reduced-motion: reduce)').matches })
}

function resetView() {
  map?.fitBounds(bounds, { padding: [24, 24], maxZoom: 10, animate: false })
}

async function loadMap() {
  status.value = '正在加载地图…'
  try {
    const [L] = await Promise.all([import('leaflet'), import('leaflet/dist/leaflet.css')])
    if (!viewport.value) return
    map = L.map(viewport.value, { scrollWheelZoom: false, minZoom: 7, maxZoom: 15 })
    bounds = L.latLngBounds(districts.map(district => district.position))
    resetView()
    const updateLabels = () => viewport.value.classList.toggle('map-overview', map.getZoom() < 11)
    map.on('zoomend', updateLabels)
    updateLabels()
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      referrerPolicy: 'strict-origin-when-cross-origin',
    }).on('tileload', () => {
      status.value = ''
    }).on('load', event => {
      if (!event.target.getContainer()?.querySelector('.leaflet-tile-loaded')) {
        status.value = '底图暂时不可用，可从区县列表选择收货区。'
      }
    }).addTo(map)

    for (const district of districts) {
      const label = document.createElement('span')
      label.textContent = district.name
      const icon = L.divIcon({ html: label, className: 'district-pin', iconSize: [0, 0] })
      markers.set(district.name, L.marker(district.position, { icon, title: district.name + '区' })
        .on('click', () => selectDistrict(district)).addTo(map))
    }
    highlight()
    ready.value = true
    resizeObserver = new ResizeObserver(() => map?.invalidateSize({ pan: false }))
    resizeObserver.observe(viewport.value)
  } catch {
    status.value = '地图暂时不可用，可从区县列表选择收货区。'
  }
}

onUnmounted(() => {
  resizeObserver?.disconnect()
  map?.remove()
  map = undefined
})
</script>

<template>
  <section id="beijing" class="section beijing" aria-labelledby="beijing-title">
    <div class="wrap">
      <div class="section-head" data-reveal>
        <div><p class="eyebrow">北京配送</p><h2 id="beijing-title">从通州出发，北京 16 区可达</h2></div>
        <p>选择收货区，查看从通州出发的配送连线。<br>具体到货时间和配送条件按地址及采购量确认。</p>
      </div>
      <div class="beijing-layout">
        <div class="map-frame">
          <DeliveryRoutes v-show="!street" :selected="selected" :revision="revision" @select="selectDistrict"/>
          <button class="switch" type="button" @click="switchView">{{ street ? '返回配送图' : '查看街道地图' }}</button>
          <div v-show="street" class="street-map">
            <div ref="viewport" class="map-viewport" role="group" aria-label="北京行政区交互地图"></div>
            <p v-if="status" role="status" class="map-status">{{ status }}</p>
            <button v-if="ready && !status" type="button" class="map-reset" @click="resetView">查看全市</button>
          </div>
        </div>
        <div class="district-panel">
          <p class="eyebrow">收货区域</p>
          <div class="district-list" role="group" aria-label="选择北京市行政区">
            <button v-for="district in districts" :key="district.name" type="button" :aria-pressed="selected === district.name" @click="selectDistrict(district)">{{ district.name }}</button>
          </div>
          <div class="district-summary" aria-live="polite">
            <h3><MapPin :size="20" aria-hidden="true" />{{ selected === '通州' ? '通州 · 配送起点' : '通州 → ' + selected + '区' }}</h3>
            <p>{{ selected === '通州' ? '海盛鼎铭总部所在区。' : '点击下方按钮，将收货区填入询价单。' }}</p>
          </div>
          <a class="button primary" href="#inquiry" @click="$emit('inquire', selected)">按此区域询价 <ArrowRight :size="17" /></a>
          <a class="text-link" :href="mapLink" target="_blank" rel="noopener noreferrer">在高德地图查看 <ExternalLink :size="15" /></a>
        </div>
      </div>
      <a class="credit" href="https://datav.aliyun.com/portal/school/atlas/area_selector" target="_blank" rel="noopener noreferrer">区划数据来源 · 阿里云 DataV GeoAtlas ↗</a>
    </div>
  </section>
</template>

<style scoped>
.beijing { background: #fff; }
#beijing-title { text-wrap: balance; }
.beijing-layout { display: grid; grid-template-columns: minmax(0, 1.7fr) minmax(270px, 1fr); border: 1px solid var(--line); border-radius: 16px; overflow: hidden; }
.map-frame { position: relative; isolation: isolate; display: grid; background: #e3edf7; }
.street-map { display:grid; }
.switch { position:absolute; right:14px; top:14px; z-index:610; background:white; color:#144592; border:1px solid #c5dbff; border-radius:30px; padding:9px 14px; font-size:.84rem; font-weight:650; }
.credit { display:inline-block; margin-top:10px; font-size:.75rem; color:#536b87; }
.map-viewport { min-height: 490px; }
.map-status, .map-reset { position: absolute; right: 12px; top: 66px; padding: 8px 12px; border: 1px solid #c6d7eb; background: #fff; border-radius: 6px; color: #163b6a; z-index: 600; font-size: .85rem; }
.map-viewport :deep(.district-pin span) { display: block; width: max-content; transform: translate(-50%, -50%); padding: 4px 8px; border: 1px solid #8cb4e3; border-radius: 18px; background: white; color: #154480; font-weight: 750; box-shadow: 0 2px 6px #102d4c26; }
.map-viewport :deep(.district-pin.is-selected span) { background: #1456cc; border-color: #1456cc; color: #fff; }
.map-overview :deep(.district-pin:not(.is-selected):not(:focus-visible) span) { width: 12px; height: 12px; padding: 0; overflow: hidden; font-size: 0; background: #2675d5; border: 2px solid white; }
.map-viewport :deep(.district-pin:focus-visible span) { outline: 3px solid #1559de; outline-offset: 2px; }
.district-panel { background: #f4f8ff; padding: clamp(18px, 3vw, 42px); align-content: center; }
.district-list { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; }
.district-list button { padding: 6px 3px; min-height: 36px; border: 1px solid #c6d7eb; border-radius: 6px; color: #173b66; background: #fff; }
.district-list button[aria-pressed=true] { background: #1456cc; color: #fff; border-color: #1456cc; }
.district-summary { margin: 24px 0 14px; }
.district-summary h3 { display: flex; align-items: center; gap: 8px; font-size: 1.2rem; }
.district-summary p { margin-top: 6px; }
.district-panel .text-link { display: flex; margin-top: 12px; }
@media (max-width: 760px) {
  .beijing-layout { grid-template-columns: 1fr; }
  .map-viewport { min-height: 350px; }
}
</style>
