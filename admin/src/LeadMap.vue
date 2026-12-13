<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import 'ol/ol.css'
import OlMap from 'ol/Map'
import View from 'ol/View'
import TileLayer from 'ol/layer/Tile'
import VectorLayer from 'ol/layer/Vector'
import HeatmapLayer from 'ol/layer/Heatmap'
import XYZ from 'ol/source/XYZ'
import VectorSource from 'ol/source/Vector'
import Cluster from 'ol/source/Cluster'
import Feature from 'ol/Feature'
import Point from 'ol/geom/Point'
import LineString from 'ol/geom/LineString'
import { circular } from 'ol/geom/Polygon'
import { fromLonLat, transformExtent } from 'ol/proj'
import { boundingExtent, containsCoordinate } from 'ol/extent'
import { Circle as CircleStyle, Fill, Stroke, Style, Text } from 'ol/style'
import type { FeatureLike } from 'ol/Feature'
import LeadDetail from './LeadDetail.vue'
import { CATEGORIES, DISTRICTS, catColor, catLabel, fetchBrief, fetchPoints, planRoute, type Lead, type LeadFilter, type Point as P } from './leads'

const el = ref<HTMLDivElement>()
const map = shallowRef<OlMap>()
const points = shallowRef<P[]>([])
const loading = ref(false)
const error = ref('')
const selected = ref<number>()
const route = shallowRef<{ center: Lead; order: Lead[]; total: number }>()
const inView = shallowRef<P[]>([])

const filter = reactive({ cats: new Set(['hotel', 'resort', 'property', 'cleaning', 'office', 'mall', 'restaurant', 'school', 'medical', 'gov', 'eldercare']),
  district: '', minScore: 0, hasPhone: false })
const layers = reactive({ heat: true, points: true, dark: true, weight: 'score' as 'score' | 'count' })

// ---------- 图层 ----------
// 高德瓦片与数据同为 GCJ-02，点位不偏。暗色模式用 CSS 滤镜反色。
const base = new TileLayer({
  className: 'ol-base',
  source: new XYZ({ url: 'https://webrd0{1-4}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}', maxZoom: 18 }),
})
const pointSource = new VectorSource()
const heat = new HeatmapLayer({
  source: pointSource, blur: 18, radius: 9, opacity: .85,
  gradient: ['#1b0c41', '#4a0c6b', '#a52c60', '#ed6925', '#fbb61a', '#fcffa4'],
  weight: f => layers.weight === 'score' ? Math.max(f.get('score'), 10) / 100 : .35,
})
const styleCache = new Map<string, Style>()
function clusterStyle(f: FeatureLike) {
  const members = f.get('features') as Feature[]
  if (members.length === 1) {
    const m = members[0], cat = m.get('category'), s = m.get('score')
    const key = `p:${cat}:${s >= 60}:${m.get('phone')}`
    if (!styleCache.has(key)) styleCache.set(key, new Style({ image: new CircleStyle({
      radius: s >= 60 ? 7 : 5, fill: new Fill({ color: catColor(cat) }),
      stroke: new Stroke({ color: m.get('phone') ? '#fff' : 'rgba(255,255,255,.35)', width: s >= 60 ? 2 : 1 }) }) }))
    return styleCache.get(key)!
  }
  const n = members.length, hot = members.filter(m => m.get('score') >= 60).length
  const key = `c:${n}:${hot > 0}`
  if (!styleCache.has(key)) styleCache.set(key, new Style({
    image: new CircleStyle({ radius: Math.min(10 + Math.log2(n) * 3, 30),
      fill: new Fill({ color: hot ? 'rgba(232,89,12,.82)' : 'rgba(25,113,194,.8)' }),
      stroke: new Stroke({ color: 'rgba(255,255,255,.7)', width: 3 }) }),
    text: new Text({ text: String(n), fill: new Fill({ color: '#fff' }), font: 'bold 12px system-ui' }),
  }))
  return styleCache.get(key)!
}
const cluster = new VectorLayer({ source: new Cluster({ source: pointSource, distance: 38, minDistance: 12 }), style: clusterStyle })
const routeSource = new VectorSource()
const routeLayer = new VectorLayer({ source: routeSource, zIndex: 10, style: f => {
  const kind = f.get('kind')
  if (kind === 'circle') return new Style({ fill: new Fill({ color: 'rgba(51,154,240,.08)' }), stroke: new Stroke({ color: '#339af0', width: 2, lineDash: [8, 6] }) })
  if (kind === 'line') return [new Style({ stroke: new Stroke({ color: 'rgba(255,212,59,.35)', width: 10 }) }), new Style({ stroke: new Stroke({ color: '#ffd43b', width: 3 }) })]
  return new Style({ image: new CircleStyle({ radius: 11, fill: new Fill({ color: kind === 'start' ? '#e8590c' : '#ffd43b' }), stroke: new Stroke({ color: '#fff', width: 2 }) }),
    text: new Text({ text: f.get('label'), fill: new Fill({ color: '#1b1b1b' }), font: 'bold 11px system-ui' }) })
} })

// ---------- 数据 ----------
const apiFilter = computed<LeadFilter>(() => ({
  category: [...filter.cats].join(','), district: filter.district, minScore: filter.minScore || undefined, hasPhone: filter.hasPhone,
}))
let version = 0
async function load() {
  const v = ++version
  loading.value = true; error.value = ''
  try {
    const data = filter.cats.size ? await fetchPoints(apiFilter.value) : []
    if (v !== version) return
    points.value = data
    pointSource.clear()
    pointSource.addFeatures(data.map(p => new Feature({ geometry: new Point(fromLonLat([p[1], p[2]])), id: p[0], category: p[3], score: p[4], phone: p[5] })))
    updateInView()
  } catch (e) { if (v === version) error.value = e instanceof Error ? e.message : '读取失败' }
  finally { if (v === version) loading.value = false }
}
watch(apiFilter, load)
watch(() => layers.weight, () => heat.changed())
watch(() => [layers.heat, layers.points], () => { heat.setVisible(layers.heat); cluster.setVisible(layers.points) })

function updateInView() {
  const m = map.value
  if (!m) return
  const ext = transformExtent(m.getView().calculateExtent(m.getSize()), 'EPSG:3857', 'EPSG:4326')
  inView.value = points.value.filter(p => containsCoordinate(ext, [p[1], p[2]]))
}
const viewStats = computed(() => {
  const list = inView.value
  const byCat = new Map<string, number>()
  list.forEach(p => byCat.set(p[3], (byCat.get(p[3]) ?? 0) + 1))
  return { total: list.length, phones: list.filter(p => p[5]).length, hot: list.filter(p => p[4] >= 60).length,
    cats: [...byCat].sort((a, b) => b[1] - a[1]) }
})
const topInView = computed(() => [...inView.value].sort((a, b) => b[4] - a[4] || b[5] - a[5]).slice(0, 12))
const names = shallowRef(new Map<number, Lead>())
let nameVersion = 0
watch(topInView, top => {
  const v = ++nameVersion
  fetchBrief(top.map(p => p[0])).then(r => { if (v === nameVersion) names.value = new Map(r.map(l => [l.ID, l])) }).catch(() => {})
})
const totals = computed(() => ({ total: points.value.length, phones: points.value.filter(p => p[5]).length, hot: points.value.filter(p => p[4] >= 60).length }))

function open(id: number) {
  selected.value = id
  const p = points.value.find(x => x[0] === id)
  if (p && map.value) {
    const view = map.value.getView()
    if (!containsCoordinate(view.calculateExtent(map.value.getSize()), fromLonLat([p[1], p[2]])) || (view.getZoom() ?? 0) < 14)
      view.animate({ center: fromLonLat([p[1], p[2]]), zoom: Math.max(view.getZoom() ?? 0, 15), duration: 600 })
  }
}
function close() { selected.value = undefined; clearRoute() }

function showRoute(center: Lead, stops: Lead[]) {
  const { order, total } = planRoute([center.LNG!, center.LAT!], stops)
  route.value = { center, order, total }
  routeSource.clear()
  const c = fromLonLat([center.LNG!, center.LAT!])
  routeSource.addFeature(new Feature({ geometry: circular([center.LNG!, center.LAT!], 2000, 96).transform('EPSG:4326', 'EPSG:3857'), kind: 'circle' }))
  const coords = [c, ...order.map(s => fromLonLat([s.LNG!, s.LAT!]))]
  routeSource.addFeature(new Feature({ geometry: new LineString(coords), kind: 'line' }))
  routeSource.addFeature(new Feature({ geometry: new Point(c), kind: 'start', label: '起' }))
  order.forEach((s, i) => routeSource.addFeature(new Feature({ geometry: new Point(fromLonLat([s.LNG!, s.LAT!])), kind: 'stop', label: String(i + 1) })))
  map.value?.getView().fit(boundingExtent(coords), { padding: [80, 80, 80, 80], duration: 600, maxZoom: 16 })
}
function clearRoute() { route.value = undefined; routeSource.clear() }

function toggleCat(c: string) {
  const s = new Set(filter.cats)
  if (s.has(c)) s.delete(c); else s.add(c)
  filter.cats = s
}

onMounted(() => {
  const m = new OlMap({ target: el.value!, layers: [base, heat, cluster, routeLayer],
    view: new View({ center: fromLonLat([116.44, 39.93]), zoom: 11, minZoom: 8, maxZoom: 18 }) })
  m.on('singleclick', e => {
    const f = m.forEachFeatureAtPixel(e.pixel, f => f, { layerFilter: l => l === cluster })
    const members = f?.get('features') as Feature[] | undefined
    if (!members) return
    if (members.length === 1) open(members[0].get('id'))
    else m.getView().fit(boundingExtent(members.map(x => (x.getGeometry() as Point).getCoordinates())), { padding: [60, 60, 60, 60], duration: 500, maxZoom: 17 })
  })
  m.on('pointermove', e => { m.getTargetElement()!.style.cursor = m.hasFeatureAtPixel(e.pixel, { layerFilter: l => l === cluster }) ? 'pointer' : '' })
  m.on('moveend', updateInView)
  map.value = m
  load()
})
onBeforeUnmount(() => map.value?.setTarget(undefined))
const pct = (a: number, b: number) => b ? Math.round(a * 100 / b) + '%' : '-'
</script>

<template>
  <div class="lead-map" :class="{ dark: layers.dark }">
    <div ref="el" class="map"></div>

    <div class="panel left">
      <div class="title">获客地图 <small v-if="loading">加载中…</small></div>
      <div class="kpis">
        <div><b>{{ totals.total.toLocaleString() }}</b><span>线索</span></div>
        <div><b>{{ totals.phones.toLocaleString() }}</b><span>有座机 {{ pct(totals.phones, totals.total) }}</span></div>
        <div><b>{{ totals.hot.toLocaleString() }}</b><span>≥60 分</span></div>
      </div>
      <div class="cats">
        <button v-for="(m, c) in CATEGORIES" :key="c" :class="{ off: !filter.cats.has(c) }" @click="toggleCat(c)">
          <i :style="{ background: m.color }"></i>{{ m.label }}
        </button>
      </div>
      <label>区县 <select v-model="filter.district"><option value="">全部</option><option v-for="d in DISTRICTS" :key="d">{{ d }}</option></select></label>
      <label>最低评分 {{ filter.minScore }} <input v-model.number="filter.minScore" type="range" min="0" max="90" step="10"></label>
      <label class="check"><input v-model="filter.hasPhone" type="checkbox"> 只看有座机</label>
      <div class="toggles">
        <label class="check"><input v-model="layers.heat" type="checkbox"> 热力</label>
        <label class="check"><input v-model="layers.points" type="checkbox"> 点位</label>
        <label class="check"><input v-model="layers.dark" type="checkbox"> 暗色</label>
        <select v-model="layers.weight" title="热力权重"><option value="score">按评分加权</option><option value="count">按数量</option></select>
      </div>
      <p v-if="error" class="err">{{ error }}</p>
    </div>

    <div class="panel right">
      <template v-if="selected">
        <button class="close" @click="close">✕ 返回</button>
        <div v-if="route" class="route">
          <b>拜访路线：{{ route.order.length }} 站，约 {{ (route.total / 1000).toFixed(1) }} km（直线）</b>
          <ol><li v-for="s in route.order" :key="s.ID"><a href="#" @click.prevent="open(s.ID)">{{ s.NAME }}</a>
            <small>{{ catLabel(s.CATEGORY) }} · {{ s.SCORE }} 分 · {{ s.DIST }} m</small></li></ol>
          <button @click="clearRoute">清除路线</button>
        </div>
        <LeadDetail :id="selected" @route="showRoute" @changed="load" @open="open" />
      </template>
      <template v-else>
        <div class="title">当前视野</div>
        <p class="muted">{{ viewStats.total.toLocaleString() }} 条线索 · {{ viewStats.phones }} 有座机 · {{ viewStats.hot }} 条 ≥60 分</p>
        <div class="bars">
          <div v-for="[c, n] in viewStats.cats" :key="c" class="bar">
            <span>{{ catLabel(c) }}</span><i :style="{ width: (n * 100 / Math.max(viewStats.total, 1)) + '%', background: catColor(c) }"></i><b>{{ n }}</b>
          </div>
        </div>
        <div class="title">视野内优先联系 Top 12</div>
        <button v-for="p in topInView" :key="p[0]" class="top" @click="open(p[0])">
          <i :style="{ background: catColor(p[3]) }"></i><span>{{ names.get(p[0])?.NAME ?? '#' + p[0] }}</span><b>{{ p[4] }}</b><small>{{ p[5] ? '有座机' : '无座机' }}</small>
        </button>
        <p class="muted hint">拖动、缩放地图，右侧随视野更新。点击点位查看详情，再一键规划周边拜访路线。</p>
      </template>
    </div>
  </div>
</template>

<style scoped>
.lead-map { position: relative; height: calc(100vh - 150px); min-height: 560px; margin: 12px clamp(8px, 2vw, 24px); border-radius: 14px; overflow: hidden }
.map { position: absolute; inset: 0; background: #0b1726 }
.dark :deep(.ol-base) { filter: invert(1) hue-rotate(185deg) brightness(.82) contrast(.92) saturate(.6) }
.panel { position: absolute; top: 12px; max-height: calc(100% - 24px); overflow: auto; padding: 14px; border-radius: 12px;
  background: rgba(255, 255, 255, .94); box-shadow: 0 8px 30px rgba(0, 0, 0, .25); backdrop-filter: blur(6px) }
.dark .panel { background: rgba(13, 26, 43, .88); color: #e3ecf7 }
.left { left: 12px; width: 268px }
.right { right: 12px; width: min(420px, 42vw) }
.title { font-weight: 700; margin: 4px 0 8px }
.kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-bottom: 10px }
.kpis div { background: rgba(51, 154, 240, .12); border-radius: 8px; padding: 6px; text-align: center }
.kpis b { display: block; font-size: 1.15rem; color: #ffa94d }
.kpis span { font-size: .72rem; opacity: .8 }
.cats { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 8px }
.cats button { font-size: .75rem; padding: 2px 7px; border-radius: 12px; display: flex; align-items: center; gap: 4px; background: transparent; color: inherit }
.cats button.off { opacity: .35 }
.cats i, .top i { width: 9px; height: 9px; border-radius: 50%; display: inline-block }
label { display: block; font-size: .85rem; margin: 6px 0 }
label select, label input[type=range] { width: 100% }
.check { display: inline-flex; gap: 4px; align-items: center; margin-right: 10px }
.toggles { border-top: 1px solid rgba(128, 128, 128, .3); margin-top: 8px; padding-top: 6px }
.muted { opacity: .75; font-size: .85rem }
.hint { margin-top: 12px }
.bars .bar { display: grid; grid-template-columns: 76px 1fr 46px; align-items: center; gap: 6px; font-size: .8rem; margin: 3px 0 }
.bars i { height: 8px; border-radius: 4px; display: block }
.bars b { text-align: right }
button.top { display: grid; grid-template-columns: 12px 1fr 36px 52px; align-items: center; gap: 6px; width: 100%; margin: 3px 0; text-align: left; background: rgba(51, 154, 240, .1); color: inherit; border-color: transparent }
button.top b { color: #ffa94d }
button.top small { opacity: .7 }
.close { margin-bottom: 8px; background: transparent; color: inherit }
.route { background: rgba(255, 212, 59, .15); border: 1px solid rgba(255, 212, 59, .6); border-radius: 8px; padding: 8px 10px; margin-bottom: 10px }
.route ol { padding-left: 20px; margin: 6px 0 }
.route li small { display: block; opacity: .7 }
.route a { color: inherit }
.dark :deep(.lead-detail .muted) { color: #b8c6d6 }
.dark :deep(.lead-detail h3) { color: #8fb8e8 }
.dark :deep(.lead-detail a) { color: #74c0fc }
.dark :deep(.lead-detail .chain) { background: rgba(255, 169, 77, .15); color: #ffc078 }
.dark :deep(.lead-detail input), .dark :deep(.lead-detail select), .dark :deep(.lead-detail textarea), .dark select { background: #13263d; color: #e3ecf7; border: 1px solid #2c4a6b }
.err { color: #ff8787 }
</style>
