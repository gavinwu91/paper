<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import { Deck, type MapViewState } from '@deck.gl/core'
import { TileLayer } from '@deck.gl/geo-layers'
import { BitmapLayer } from '@deck.gl/layers'
import { HexagonLayer } from '@deck.gl/aggregation-layers'
import LeadDetail from './LeadDetail.vue'
import { CATEGORIES, catColor, catLabel, fetchBrief, fetchPoints, type Lead, type Point } from './leads'

const el = ref<HTMLDivElement>()
const points = shallowRef<Point[]>([])
const loading = ref(false)
const error = ref('')
const picked = shallowRef<{ count: number; avg: number; leads: Point[] }>()
const selected = ref<number>()
const names = shallowRef(new Map<number, Lead>())

const filter = reactive({ cats: new Set(['hotel', 'resort', 'property', 'cleaning', 'office', 'mall', 'restaurant']), minScore: 0, hasPhone: false })
const opts = reactive({ radius: 400, height: 6, color: 'score' as 'score' | 'count', rotate: false, dark: true })

// 平均分配色：蓝（低）→ 橙红（高）
const COLORS: [number, number, number][] = [[1, 152, 189], [73, 227, 206], [216, 254, 181], [254, 237, 177], [254, 173, 84], [209, 55, 78]]
const TILE_URLS = [1, 2, 3, 4].map(i => `https://webrd0${i}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}`)

let deck: Deck | undefined
let viewState: MapViewState = { longitude: 116.42, latitude: 39.9, zoom: 10.3, pitch: 52, bearing: -18, maxPitch: 75 }
const elevation = ref(0)   // 加载后从 0 升起，柱子"长出来"的动画
let raf = 0

function layers() {
  return [
    new TileLayer({
      id: 'base', data: TILE_URLS, minZoom: 0, maxZoom: 18, tileSize: 256,
      updateTriggers: { renderSubLayers: opts.dark },
      renderSubLayers: (props: any) => {
        const [[w, s], [e, n]] = props.tile.boundingBox
        return new BitmapLayer(props, { data: undefined, image: props.data, bounds: [w, s, e, n],
          desaturate: opts.dark ? .85 : 0, tintColor: opts.dark ? [70, 95, 140] : [255, 255, 255] })
      },
    }),
    new HexagonLayer<Point>({
      id: 'hex', data: points.value, pickable: true, extruded: true, gpuAggregation: false,
      getPosition: p => [p[1], p[2]], radius: opts.radius, coverage: .86, upperPercentile: 99.5,
      elevationScale: elevation.value, elevationRange: [0, 1200],
      getElevationWeight: 1, elevationAggregation: 'SUM',
      getColorWeight: p => opts.color === 'score' ? p[4] : 1, colorAggregation: opts.color === 'score' ? 'MEAN' : 'SUM',
      colorRange: COLORS, opacity: .9,
      material: { ambient: .64, diffuse: .6, shininess: 32, specularColor: [51, 51, 51] },
      transitions: { elevationScale: 1400 },
      updateTriggers: { getColorWeight: opts.color },
    }),
  ]
}
function render() { deck?.setProps({ layers: layers() }) }

let version = 0
async function load() {
  const v = ++version
  loading.value = true; error.value = ''
  try {
    const data = filter.cats.size ? await fetchPoints({ category: [...filter.cats].join(','), minScore: filter.minScore || undefined, hasPhone: filter.hasPhone }) : []
    if (v !== version) return
    points.value = data
    picked.value = undefined
    elevation.value = 0
    render()
    requestAnimationFrame(() => { elevation.value = opts.height; render() })
  } catch (e) { if (v === version) error.value = e instanceof Error ? e.message : '读取失败' }
  finally { if (v === version) loading.value = false }
}
watch(() => [filter.minScore, filter.hasPhone, filter.cats], load)
watch(() => [opts.radius, opts.color, opts.dark], render)
watch(() => opts.height, h => { elevation.value = h; render() })
watch(() => opts.rotate, on => { cancelAnimationFrame(raf); if (on) spin() })

function spin() {
  viewState = { ...viewState, bearing: (viewState.bearing ?? 0) + .12 }
  deck?.setProps({ viewState })
  raf = requestAnimationFrame(spin)
}
function toggleCat(c: string) {
  const s = new Set(filter.cats)
  if (s.has(c)) s.delete(c); else s.add(c)
  filter.cats = s
}

onMounted(() => {
  deck = new Deck({
    parent: el.value!, viewState, controller: true, layers: [],
    onViewStateChange: ({ viewState: vs }) => { viewState = vs as MapViewState; deck?.setProps({ viewState }); return vs },
    getCursor: ({ isHovering }) => isHovering ? 'pointer' : 'grab',
    getTooltip: ({ object }: any) => object && {
      html: `<b>${object.count} 条线索</b><br>${opts.color === 'score' ? '平均分 ' + Math.round(object.colorValue) : ''}<br><small>点击查看这一格</small>`,
      style: { background: 'rgba(13,26,43,.92)', color: '#e3ecf7', borderRadius: '6px', fontSize: '12px' },
    },
    onClick: ({ object }: any) => {
      if (!object?.pointIndices) return
      const leads = (object.pointIndices as number[]).map(i => points.value[i]).sort((a, b) => b[4] - a[4] || b[5] - a[5])
      picked.value = { count: object.count, avg: Math.round(leads.reduce((s, p) => s + p[4], 0) / Math.max(leads.length, 1)), leads }
      selected.value = undefined
      fetchBrief(leads.slice(0, 30).map(p => p[0])).then(r => { names.value = new Map(r.map(l => [l.ID, l])) }).catch(() => {})
    },
  })
  if (import.meta.env.DEV) (window as any).__deck = deck
  load()
})
onBeforeUnmount(() => { cancelAnimationFrame(raf); deck?.finalize() })

const total = computed(() => points.value.length)
const catsInPick = computed(() => {
  const m = new Map<string, number>()
  picked.value?.leads.forEach(p => m.set(p[3], (m.get(p[3]) ?? 0) + 1))
  return [...m].sort((a, b) => b[1] - a[1])
})
</script>

<template>
  <div class="hex" :class="{ dark: opts.dark }">
    <div ref="el" class="deck"></div>

    <div class="panel left">
      <div class="title">立体热力 <small v-if="loading">加载中…</small></div>
      <p class="muted">柱子越高 = 线索越密；颜色越红 = {{ opts.color === 'score' ? '平均分越高' : '数量越多' }}。按住右键（或 Ctrl + 拖动）可旋转、倾斜。</p>
      <p class="big">{{ total.toLocaleString() }} <small>条线索参与统计</small></p>
      <div class="cats">
        <button v-for="(m, c) in CATEGORIES" :key="c" :class="{ off: !filter.cats.has(c) }" @click="toggleCat(c)"><i :style="{ background: m.color }"></i>{{ m.label }}</button>
      </div>
      <label>格子半径 {{ opts.radius }} 米 <input v-model.number="opts.radius" type="range" min="150" max="1500" step="50"></label>
      <label>柱子高度 <input v-model.number="opts.height" type="range" min="1" max="20" step="1"></label>
      <label>最低评分 {{ filter.minScore }} <input v-model.number="filter.minScore" type="range" min="0" max="90" step="10"></label>
      <label>颜色表示 <select v-model="opts.color"><option value="score">平均评分（质量）</option><option value="count">线索数量（密度）</option></select></label>
      <label class="check"><input v-model="filter.hasPhone" type="checkbox"> 只看有座机</label>
      <label class="check"><input v-model="opts.rotate" type="checkbox"> 自动旋转</label>
      <label class="check"><input v-model="opts.dark" type="checkbox"> 暗色底图</label>
      <div class="legend"><span>低</span><i v-for="(c, i) in COLORS" :key="i" :style="{ background: `rgb(${c.join(',')})` }"></i><span>高</span></div>
      <p v-if="error" class="err">{{ error }}</p>
    </div>

    <div v-if="picked" class="panel right">
      <button class="close" @click="selected ? selected = undefined : picked = undefined">{{ selected ? '← 返回这一格' : '✕ 关闭' }}</button>
      <LeadDetail v-if="selected" :id="selected" @route="() => {}" @open="id => selected = id" />
      <template v-else>
        <div class="title">这一格：{{ picked.count }} 条线索，平均 {{ picked.avg }} 分</div>
        <div class="mix"><span v-for="[c, n] in catsInPick" :key="c"><i :style="{ background: catColor(c) }"></i>{{ catLabel(c) }} {{ n }}</span></div>
        <button v-for="p in picked.leads.slice(0, 30)" :key="p[0]" class="row" @click="selected = p[0]">
          <i :style="{ background: catColor(p[3]) }"></i><span>{{ names.get(p[0])?.NAME ?? '#' + p[0] }}</span><b>{{ p[4] }}</b><small>{{ p[5] ? '有座机' : '' }}</small>
        </button>
        <p v-if="picked.leads.length > 30" class="muted">只列出评分最高的 30 条</p>
      </template>
    </div>
  </div>
</template>

<style scoped>
.hex { position: relative; height: calc(100vh - 150px); min-height: 560px; margin: 12px clamp(8px, 2vw, 24px); border-radius: 14px; overflow: hidden; background: #0b1726 }
.deck { position: absolute; inset: 0 }
.panel { position: absolute; top: 12px; max-height: calc(100% - 24px); overflow: auto; padding: 14px; border-radius: 12px; z-index: 2;
  background: rgba(255, 255, 255, .94); box-shadow: 0 8px 30px rgba(0, 0, 0, .3); backdrop-filter: blur(6px) }
.dark .panel { background: rgba(13, 26, 43, .88); color: #e3ecf7 }
.left { left: 12px; width: 270px }
.right { right: 12px; width: min(420px, 42vw) }
.title { font-weight: 700; margin: 2px 0 8px }
.muted { opacity: .75; font-size: .82rem; margin: 4px 0 }
.big { font-size: 1.6rem; font-weight: 700; color: #ffa94d; margin: 6px 0 }
.big small { font-size: .78rem; color: inherit; opacity: .7; font-weight: 400 }
.cats { display: flex; flex-wrap: wrap; gap: 4px; margin: 6px 0 }
.cats button { font-size: .75rem; padding: 2px 7px; border-radius: 12px; display: flex; align-items: center; gap: 4px; background: transparent; color: inherit }
.cats button.off { opacity: .35 }
i { width: 9px; height: 9px; border-radius: 50%; display: inline-block }
label { display: block; font-size: .85rem; margin: 6px 0 }
label input[type=range], label select { width: 100% }
.check { display: inline-flex; gap: 4px; align-items: center; margin-right: 10px }
.legend { display: flex; align-items: center; gap: 2px; font-size: .75rem; margin-top: 8px }
.legend i { width: 28px; height: 8px; border-radius: 2px }
.legend span { margin: 0 4px }
.mix { display: flex; flex-wrap: wrap; gap: 8px; font-size: .8rem; margin-bottom: 8px }
.mix span { display: flex; align-items: center; gap: 4px }
button.row { display: grid; grid-template-columns: 12px 1fr 36px 52px; align-items: center; gap: 6px; width: 100%; margin: 3px 0; text-align: left; background: rgba(51, 154, 240, .12); color: inherit; border-color: transparent }
button.row b { color: #ffa94d }
.close { margin-bottom: 8px; background: transparent; color: inherit }
.dark select { background: #13263d; color: #e3ecf7; border: 1px solid #2c4a6b }
.dark :deep(.lead-detail .muted) { color: #b8c6d6 }
.dark :deep(.lead-detail h3) { color: #8fb8e8 }
.dark :deep(.lead-detail a) { color: #74c0fc }
.dark :deep(.lead-detail input), .dark :deep(.lead-detail select), .dark :deep(.lead-detail textarea) { background: #13263d; color: #e3ecf7; border: 1px solid #2c4a6b }
.err { color: #ff8787 }
</style>
