<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import { Graph, type EdgeData, type NodeData } from '@antv/g6'
import { api } from './api'
import LeadDetail from './LeadDetail.vue'

interface Brand { BRAND: string; SITES: number; BUILDINGS: number; SITES_WITH_PHONE: number; BEST_SCORE: number }
interface Site { ID: number; NAME: string; BRAND: string; ADDRESS?: string; PHONE?: string; SCORE: number; DISTRICT?: string }
interface Building { ID: number; NAME: string; ADDRESS?: string; DISTRICT?: string; PHONE?: string; SCORE: number }
interface Edge { SITE_ID: number; BUILDING_ID: number; METHOD: string; CONFIDENCE: number; DISTANCE_M?: number }
interface Network { brands: Brand[]; sites: Site[]; buildings: Building[]; edges: Edge[]; totals: { SITES: number; BUILDINGS: number; OFFICES: number } }

const el = ref<HTMLDivElement>()
const net = shallowRef<Network>()
const error = ref('')
const limit = ref(40)
const strict = ref(false)
const focusBrand = ref<string>()
const selected = ref<number>()
let graph: Graph | undefined

const PALETTE = ['#ff6b6b', '#4dabf7', '#ffd43b', '#69db7c', '#da77f2', '#ff922b', '#38d9a9', '#748ffc', '#f783ac', '#a9e34b']
const METHOD: Record<string, { label: string; color: string }> = {
  address: { label: '物业地址在楼内', color: '#69db7c' },
  name: { label: '物业名称含楼名', color: '#4dabf7' },
  nearby: { label: '距离很近（推测）', color: '#868e96' },
  manual: { label: '人工确认', color: '#ffd43b' },
}
const brandColor = computed(() => new Map(net.value?.brands.map((b, i) => [b.BRAND, PALETTE[i % PALETTE.length]]) ?? []))

function build(n: Network) {
  const siteBrand = new Map(n.sites.map(s => [s.ID, s.BRAND]))
  const nodes: NodeData[] = [
    ...n.brands.map(b => ({ id: 'b:' + b.BRAND, data: { kind: 'brand', name: b.BRAND, buildings: b.BUILDINGS, sites: b.SITES, color: brandColor.value.get(b.BRAND) } })),
    ...n.buildings.map(o => ({ id: 'o:' + o.ID, data: { kind: 'building', name: o.NAME, leadId: o.ID, district: o.DISTRICT, score: o.SCORE } })),
  ]
  const seen = new Set<string>()
  const edges: EdgeData[] = []
  for (const e of n.edges) {
    const brand = siteBrand.get(e.SITE_ID)
    const id = `b:${brand}->o:${e.BUILDING_ID}`
    if (!brand || seen.has(id)) continue
    seen.add(id)
    edges.push({ id, source: 'b:' + brand, target: 'o:' + e.BUILDING_ID, data: { method: e.METHOD, confidence: e.CONFIDENCE, color: brandColor.value.get(brand) } })
  }
  // 覆盖楼宇最多的前 6 个品牌画出"势力范围"轮廓
  const hulls = n.brands.slice(0, 6).filter(b => b.BUILDINGS >= 3).map((b, i) => ({
    type: 'hull', key: 'hull-' + i, members: ['b:' + b.BRAND, ...edges.filter(e => e.source === 'b:' + b.BRAND).map(e => e.target as string)],
    fill: brandColor.value.get(b.BRAND), fillOpacity: .08, stroke: brandColor.value.get(b.BRAND), strokeOpacity: .5, lineWidth: 1, padding: 14, corner: 'smooth' as const,
  }))
  return { nodes, edges, hulls }
}

async function load() {
  error.value = ''
  try {
    const n = await api<Network>(`leads/property-network?limit=${limit.value}&minConfidence=${strict.value ? 0.8 : 0.5}`)
    net.value = n
    const { nodes, edges, hulls } = build(n)
    graph?.destroy()
    graph = new Graph({
      container: el.value!, autoFit: 'view', padding: [30, 40, 30, 330], theme: 'dark', background: 'transparent', animation: true,
      data: { nodes, edges },
      node: {
        type: 'circle',
        style: {
          size: (d: NodeData) => d.data!.kind === 'brand' ? 18 + Math.sqrt(d.data!.buildings as number) * 9 : 7 + (d.data!.score as number) / 12,
          fill: (d: NodeData) => d.data!.kind === 'brand' ? d.data!.color as string : '#c5d6ea',
          stroke: (d: NodeData) => d.data!.kind === 'brand' ? '#fff' : '#3b5675',
          lineWidth: (d: NodeData) => d.data!.kind === 'brand' ? 2 : 1,
          shadowColor: (d: NodeData) => d.data!.kind === 'brand' ? d.data!.color as string : undefined,
          shadowBlur: (d: NodeData) => d.data!.kind === 'brand' ? 18 : 0,
          labelText: (d: NodeData) => d.data!.kind === 'brand' ? `${d.data!.name}（${d.data!.buildings} 栋）` : (nodes.length < 160 ? d.data!.name as string : ''),
          labelFill: (d: NodeData) => d.data!.kind === 'brand' ? '#fff' : '#9fb3c8',
          labelFontSize: (d: NodeData) => d.data!.kind === 'brand' ? 12 : 9,
          labelFontWeight: (d: NodeData) => d.data!.kind === 'brand' ? 700 : 400,
          labelPlacement: 'bottom', labelBackground: false,
        },
        state: { active: { halo: true, haloStrokeOpacity: .35 }, inactive: { fillOpacity: .25, labelFillOpacity: .3 } },
      },
      edge: {
        type: 'line',
        style: {
          stroke: (d: EdgeData) => d.data!.color as string,
          strokeOpacity: (d: EdgeData) => .25 + (d.data!.confidence as number) * .55,
          lineWidth: (d: EdgeData) => (d.data!.confidence as number) >= .8 ? 1.8 : 1,
          lineDash: (d: EdgeData) => d.data!.method === 'nearby' ? [4, 4] : 0,
        },
        state: { active: { lineWidth: 3, strokeOpacity: 1 }, inactive: { strokeOpacity: .06 } },
      },
      layout: { type: 'd3-force', link: { distance: 46, strength: .9 }, manyBody: { strength: -70 }, collide: { radius: 16 }, alphaDecay: .03 },
      behaviors: ['drag-canvas', 'zoom-canvas', 'drag-element', { type: 'hover-activate', degree: 1, inactiveState: 'inactive' }],
      plugins: [
        ...hulls,
        { type: 'tooltip', getContent: async (_e: unknown, items: any[]) => {
          const d = items[0]?.data
          if (!d) return ''
          if (d.kind === 'brand') return `<b>${d.name}</b><br>${d.sites} 个物业服务点 · 管理 ${d.buildings} 栋写字楼<br><small>点击查看服务点电话和楼宇清单</small>`
          if (d.kind === 'building') return `<b>${d.name}</b><br>${d.district ?? ''} · ${d.score} 分<br><small>点击查看详情</small>`
          const e = items[0]
          return e?.data?.method ? `关联依据：${METHOD[e.data.method]?.label ?? e.data.method}<br>可信度 ${e.data.confidence}` : ''
        } },
      ],
    })
    graph.on('node:click', (e: any) => {
      const id = String(e.target.id)
      if (id.startsWith('b:')) { focusBrand.value = id.slice(2); selected.value = undefined }
      else { selected.value = Number(id.slice(2)) }
    })
    graph.on('afterlayout', () => graph?.fitView({ when: 'always' }, { duration: 500 }))
    await graph.render()
  } catch (e) { error.value = e instanceof Error ? e.message : '读取失败' }
}

function pickBrand(b: string) {
  focusBrand.value = b
  selected.value = undefined
  graph?.focusElement('b:' + b, { duration: 600 })
}
const brandSites = computed(() => net.value?.sites.filter(s => s.BRAND === focusBrand.value) ?? [])
const brandBuildings = computed(() => {
  const ids = new Set(net.value?.edges.filter(e => brandSites.value.some(s => s.ID === e.SITE_ID)).map(e => e.BUILDING_ID))
  return net.value?.buildings.filter(o => ids.has(o.ID)).sort((a, b) => b.SCORE - a.SCORE) ?? []
})
const coverage = computed(() => {
  const t = net.value?.totals
  return t && t.OFFICES ? Math.round(t.BUILDINGS * 1000 / t.OFFICES) / 10 : 0
})
onMounted(load)
onBeforeUnmount(() => graph?.destroy())
</script>

<template>
  <div class="pn">
    <div ref="el" class="canvas"></div>

    <div class="panel left">
      <div class="title">物业网络：拿下谁，覆盖最多楼宇</div>
      <p class="muted">写字楼的纸品通常由物业公司统一采购。系统按"物业地址在楼内、物业名称含楼名、距离很近"推测管理关系，联系前请电话核实。</p>
      <div v-if="net" class="kpis">
        <div><b>{{ net.totals.SITES }}</b><span>物业服务点</span></div>
        <div><b>{{ net.totals.BUILDINGS }}</b><span>已关联写字楼</span></div>
        <div><b>{{ coverage }}%</b><span>写字楼覆盖率</span></div>
      </div>
      <label>显示品牌数 <select v-model.number="limit" @change="load"><option :value="20">前 20</option><option :value="40">前 40</option><option :value="80">前 80</option></select></label>
      <label class="check"><input v-model="strict" type="checkbox" @change="load"> 只看强证据（地址、名称）</label>
      <div class="legend">
        <span v-for="(m, k) in METHOD" :key="k"><i :style="{ background: m.color }"></i>{{ m.label }}</span>
      </div>
      <div class="title">覆盖楼宇排行</div>
      <button v-for="(b, i) in net?.brands.slice(0, 15)" :key="b.BRAND" class="rank" :class="{ on: b.BRAND === focusBrand }" @click="pickBrand(b.BRAND)">
        <em>{{ i + 1 }}</em><i :style="{ background: brandColor.get(b.BRAND) }"></i><span>{{ b.BRAND }}</span><b>{{ b.BUILDINGS }} 栋</b>
        <small>{{ b.SITES }} 点{{ b.SITES_WITH_PHONE ? ' · 有电话' : '' }}</small>
      </button>
      <p v-if="error" class="err">{{ error }}</p>
    </div>

    <div v-if="focusBrand || selected" class="panel right">
      <button class="close" @click="selected ? selected = undefined : focusBrand = undefined">{{ selected && focusBrand ? '← 返回 ' + focusBrand : '✕ 关闭' }}</button>
      <LeadDetail v-if="selected" :id="selected" @route="() => {}" @open="id => selected = id" />
      <template v-else-if="focusBrand">
        <div class="title" :style="{ color: brandColor.get(focusBrand) }">{{ focusBrand }}</div>
        <p class="muted">先打物业服务点的电话，问清楚纸品由项目采购还是公司总部统一采购。</p>
        <div class="sub">物业服务点（{{ brandSites.length }}）</div>
        <button v-for="s in brandSites" :key="s.ID" class="row" @click="selected = s.ID">
          <span>{{ s.NAME }}<small>{{ [s.DISTRICT, s.ADDRESS].filter(Boolean).join(' · ') }}</small></span><b>{{ s.PHONE?.split(',')[0] ?? '无电话' }}</b>
        </button>
        <div class="sub">管理的写字楼（{{ brandBuildings.length }}）</div>
        <button v-for="o in brandBuildings" :key="o.ID" class="row" @click="selected = o.ID">
          <span>{{ o.NAME }}<small>{{ [o.DISTRICT, o.ADDRESS].filter(Boolean).join(' · ') }}</small></span><b>{{ o.SCORE }} 分</b>
        </button>
      </template>
    </div>
  </div>
</template>

<style scoped>
.pn { position: relative; height: calc(100vh - 150px); min-height: 560px; margin: 12px clamp(8px, 2vw, 24px); border-radius: 14px; overflow: hidden;
  background: radial-gradient(circle at 50% 40%, #142c4f, #060d18 75%); color: #e3ecf7 }
.canvas { position: absolute; inset: 0 }
.panel { position: absolute; top: 12px; max-height: calc(100% - 24px); overflow: auto; padding: 14px; border-radius: 12px; z-index: 2;
  background: rgba(13, 26, 43, .88); box-shadow: 0 8px 30px rgba(0, 0, 0, .35); backdrop-filter: blur(6px) }
.left { left: 12px; width: 290px }
.right { right: 12px; width: min(420px, 42vw) }
.title { font-weight: 700; margin: 6px 0 8px }
.sub { font-weight: 600; margin: 12px 0 4px; color: #8fb8e8; font-size: .9rem }
.muted { opacity: .75; font-size: .82rem; margin: 4px 0 }
.kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin: 10px 0 }
.kpis div { background: rgba(51, 154, 240, .14); border-radius: 8px; padding: 6px; text-align: center }
.kpis b { display: block; font-size: 1.15rem; color: #ffa94d }
.kpis span { font-size: .72rem; opacity: .8 }
label { display: block; font-size: .85rem; margin: 6px 0 }
label select { width: 100%; background: #13263d; color: #e3ecf7; border: 1px solid #2c4a6b }
.check { display: inline-flex; gap: 4px; align-items: center }
.legend { display: flex; flex-wrap: wrap; gap: 8px; font-size: .75rem; margin: 8px 0 }
.legend span { display: flex; align-items: center; gap: 4px }
i { width: 10px; height: 10px; border-radius: 50%; display: inline-block; flex: none }
button.rank { display: grid; grid-template-columns: 18px 12px 1fr auto; grid-template-rows: auto auto; column-gap: 6px; align-items: center; width: 100%; margin: 3px 0;
  text-align: left; background: rgba(51, 154, 240, .1); color: inherit; border-color: transparent }
button.rank.on { border-color: #ffa94d }
button.rank em { font-style: normal; opacity: .6; font-size: .8rem }
button.rank b { color: #ffa94d; font-size: .85rem }
button.rank small { grid-column: 3 / -1; opacity: .65; font-size: .72rem }
button.row { display: flex; justify-content: space-between; gap: 8px; width: 100%; margin: 3px 0; text-align: left; background: rgba(51, 154, 240, .1); color: inherit; border-color: transparent }
button.row small { display: block; opacity: .65; font-size: .72rem }
button.row b { color: #ffa94d; white-space: nowrap; font-size: .85rem }
.close { margin-bottom: 8px; background: transparent; color: inherit }
:deep(.lead-detail .muted) { color: #b8c6d6 }
:deep(.lead-detail h3) { color: #8fb8e8 }
:deep(.lead-detail a) { color: #74c0fc }
:deep(.lead-detail .chain) { background: rgba(255, 169, 77, .15); color: #ffc078 }
:deep(.lead-detail input), :deep(.lead-detail select), :deep(.lead-detail textarea) { background: #13263d; color: #e3ecf7; border: 1px solid #2c4a6b }
.err { color: #ff8787 }
</style>
