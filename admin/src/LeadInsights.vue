<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, shallowRef } from 'vue'
import * as echarts from 'echarts'
import { api } from './api'
import { catColor, catLabel, money } from './leads'

type Row = Record<string, any>
interface Stats { totals: Row; contacted: number; intent: number; byDistrict: Row[]; scoreBuckets: Row[]; brands: Row[]; sources: Row[]; tenders: Row }
interface Graph { nodes: { id: string; name: string; kind: string; value: number; category?: string; leadId?: number }[]; links: { source: string; target: string; value: number }[] }

const stats = shallowRef<Stats>()
const error = ref('')
const refs = { funnel: ref<HTMLDivElement>(), district: ref<HTMLDivElement>(), score: ref<HTMLDivElement>(), brands: ref<HTMLDivElement>(), graph: ref<HTMLDivElement>(), sources: ref<HTMLDivElement>() }
const { funnel, district, score, brands, graph, sources } = refs
const charts: echarts.ECharts[] = []
let observer: ResizeObserver | undefined

const n = (v: unknown) => Number(v ?? 0)
const base = { backgroundColor: 'transparent', textStyle: { fontFamily: 'system-ui' }, tooltip: { confine: true } }
function chart(el: HTMLDivElement | undefined, option: echarts.EChartsOption) {
  if (!el) return
  const c = echarts.init(el, 'dark')
  c.setOption({ ...base, ...option })
  charts.push(c)
  return c
}
const sourceLabel: Record<string, string> = { amap: '高德地图', ccgp: '政府采购网', open_data: '开放数据', website: '官网', manual: '手工' }

onMounted(async () => {
  try {
    const [s, gd] = await Promise.all([api<Stats>('leads/stats'), api<Graph>('leads/graph?brands=15')])
    stats.value = s
    await Promise.resolve()
    const t = s.totals
    chart(funnel.value, {
      tooltip: { trigger: 'item', formatter: '{b}：{c}' },
      series: [{ type: 'funnel', left: '8%', width: '84%', top: 10, bottom: 10, minSize: '8%', sort: 'none', gap: 3,
        label: { formatter: '{b}  {c}', color: '#fff' },
        data: [
          { name: '采集线索', value: n(t.TOTAL) }, { name: '有座机', value: n(t.WITH_PHONE) }, { name: '高分 ≥60', value: n(t.HIGH) },
          { name: '已联系', value: n(s.contacted) }, { name: '有意向', value: n(s.intent) }, { name: '已转客户', value: n(t.CONVERTED) },
        ].map((d, i) => ({ ...d, itemStyle: { color: ['#4263eb', '#339af0', '#22b8cf', '#20c997', '#fab005', '#fd7e14'][i] } })) }],
    })

    const districts = [...new Set(s.byDistrict.map(r => r.DISTRICT as string))]
      .map(d => ({ d, total: s.byDistrict.filter(r => r.DISTRICT === d).reduce((a, r) => a + n(r.N), 0) }))
      .sort((a, b) => b.total - a.total).map(x => x.d)
    const cats = [...new Set(s.byDistrict.map(r => r.CATEGORY as string))]
    chart(district.value, {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { top: 0, textStyle: { fontSize: 11 } },
      grid: { left: 40, right: 12, top: 50, bottom: 50 },
      xAxis: { type: 'category', data: districts, axisLabel: { rotate: 40, fontSize: 11 } },
      yAxis: { type: 'value' },
      series: cats.map(c => ({ name: catLabel(c), type: 'bar', stack: 'all', itemStyle: { color: catColor(c) }, emphasis: { focus: 'series' },
        data: districts.map(d => n(s.byDistrict.find(r => r.DISTRICT === d && r.CATEGORY === c)?.N)) })),
    })

    chart(score.value, {
      tooltip: { trigger: 'axis' },
      grid: { left: 44, right: 12, top: 20, bottom: 30 },
      xAxis: { type: 'category', data: s.scoreBuckets.map(r => `${r.BUCKET}-${n(r.BUCKET) + 9}`) },
      yAxis: { type: 'value' },
      series: [{ type: 'bar', barWidth: '70%', data: s.scoreBuckets.map(r => ({ value: n(r.N),
        itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, n(r.BUCKET) >= 60
          ? [{ offset: 0, color: '#ffa94d' }, { offset: 1, color: '#e8590c' }]
          : [{ offset: 0, color: '#74c0fc' }, { offset: 1, color: '#1c7ed6' }]), borderRadius: [4, 4, 0, 0] } })) }],
    })

    const b = [...s.brands].reverse()
    chart(brands.value, {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' },
        formatter: (p: any) => { const r = b[p[0].dataIndex]; return `${r.BRAND}<br>${n(r.N)} 家门店 · ${n(r.PHONES)} 有座机 · 均分 ${r.AVG_SCORE}` } },
      grid: { left: 110, right: 30, top: 10, bottom: 20 },
      xAxis: { type: 'value' },
      yAxis: { type: 'category', data: b.map(r => r.BRAND), axisLabel: { fontSize: 11, width: 100, overflow: 'truncate' } },
      series: [{ type: 'bar', data: b.map(r => ({ value: n(r.N), itemStyle: { color: catColor(r.CATEGORY), borderRadius: [0, 4, 4, 0] } })),
        label: { show: true, position: 'right', fontSize: 11 } }],
    })

    chart(sources.value, {
      tooltip: { trigger: 'item', formatter: '{b}：{c} 条线索 ({d}%)' },
      series: [{ type: 'pie', roseType: 'radius', radius: ['20%', '75%'], itemStyle: { borderRadius: 6 },
        data: s.sources.map(r => ({ name: sourceLabel[r.SOURCE] ?? r.SOURCE, value: n(r.N) })) }],
    })

    const kinds = ['brand', 'district', 'buyer', 'supplier']
    const kindLabel: Record<string, string> = { brand: '连锁品牌', district: '区县', buyer: '采购单位', supplier: '中标供应商（同行）' }
    const kindColor: Record<string, string> = { brand: '#ff6b6b', district: '#4dabf7', buyer: '#20c997', supplier: '#fab005' }
    const g = chart(graph.value, {
      tooltip: { formatter: (p: any) => p.dataType === 'edge' ? '' : `${kindLabel[p.data.kind]}：${p.data.name}${p.data.kind === 'brand' ? `<br>${p.data.value} 家门店` : p.data.kind === 'buyer' ? `<br>采购约 ${p.data.value} 万` : ''}` },
      legend: { data: kinds.map(k => kindLabel[k]), top: 0, textStyle: { fontSize: 11 } },
      series: [{
        type: 'graph', layout: 'force', roam: true, draggable: true, top: 40,
        categories: kinds.map(k => ({ name: kindLabel[k], itemStyle: { color: kindColor[k] } })),
        force: { repulsion: 220, edgeLength: [40, 140], gravity: .08 },
        label: { show: true, position: 'right', fontSize: 11, color: '#dde' },
        lineStyle: { color: 'source', opacity: .45, curveness: .15 },
        emphasis: { focus: 'adjacency', lineStyle: { width: 4 } },
        data: gd.nodes.map(x => ({ ...x, category: kinds.indexOf(x.kind),
          symbolSize: x.kind === 'district' ? 14 + Math.sqrt(x.value) * 1.5 : x.kind === 'brand' ? 10 + Math.sqrt(x.value) * 3
            : x.kind === 'buyer' ? 12 + Math.sqrt(x.value) : 12,
          itemStyle: x.kind === 'brand' && x.category ? { color: catColor(x.category) } : undefined })),
        links: gd.links.map(l => ({ ...l, lineStyle: { width: Math.min(1 + Math.log2(1 + n(l.value)), 7) } })),
      }],
    })
    g?.on('click', (p: any) => { if (p.data?.leadId) window.dispatchEvent(new CustomEvent('open-lead', { detail: p.data.leadId })) })
    observer = new ResizeObserver(() => charts.forEach(c => c.resize()))
    Object.values(refs).forEach(r => r.value && observer!.observe(r.value))
  } catch (e) { error.value = e instanceof Error ? e.message : '读取失败' }
})
onBeforeUnmount(() => { observer?.disconnect(); charts.forEach(c => c.dispose()) })
</script>

<template>
  <div class="insights">
    <p v-if="error" class="err">{{ error }}</p>
    <div v-if="stats" class="kpis">
      <div><b>{{ n(stats.totals.TOTAL).toLocaleString() }}</b><span>采集线索</span></div>
      <div><b>{{ n(stats.totals.WITH_PHONE).toLocaleString() }}</b><span>有座机，可直接拨打</span></div>
      <div><b>{{ n(stats.totals.HIGH).toLocaleString() }}</b><span>高分线索 ≥60</span></div>
      <div><b>{{ n(stats.totals.CHAIN_STORES).toLocaleString() }}</b><span>连锁门店（≥3 家）</span></div>
      <div><b>{{ n(stats.tenders.BUYERS) }}</b><span>政府采购单位</span></div>
      <div><b>{{ money(n(stats.tenders.BUDGET) + n(stats.tenders.AMOUNT)) || '0' }}</b><span>招投标涉及金额</span></div>
    </div>
    <div class="grid">
      <div class="card"><h3>获客漏斗</h3><div ref="funnel" class="chart"></div></div>
      <div class="card wide"><h3>各区线索分布</h3><div ref="district" class="chart"></div></div>
      <div class="card"><h3>评分分布</h3><div ref="score" class="chart"></div></div>
      <div class="card"><h3>连锁品牌 Top 20（门店数）</h3><div ref="brands" class="chart tall"></div></div>
      <div class="card"><h3>数据来源</h3><div ref="sources" class="chart"></div></div>
      <div class="card full"><h3>关系网络：连锁品牌 → 区县，采购单位 → 中标同行 <small>可拖动、缩放，悬停高亮关联</small></h3><div ref="graph" class="chart huge"></div></div>
    </div>
  </div>
</template>

<style scoped>
.insights { background: radial-gradient(circle at 20% 0%, #13294a, #070f1c 70%); color: #dfe8f5; padding: 16px clamp(8px, 2vw, 24px); min-height: calc(100vh - 110px) }
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin-bottom: 14px }
.kpis div { background: linear-gradient(135deg, rgba(51, 154, 240, .18), rgba(51, 154, 240, .05)); border: 1px solid rgba(116, 192, 252, .25); border-radius: 12px; padding: 12px 14px }
.kpis b { display: block; font-size: 1.6rem; color: #ffa94d; letter-spacing: .5px }
.kpis span { font-size: .8rem; opacity: .8 }
.grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px }
.card { background: rgba(255, 255, 255, .04); border: 1px solid rgba(116, 192, 252, .18); border-radius: 12px; padding: 10px 12px; min-width: 0 }
.card h3 { margin: 0 0 4px; font-size: .92rem; color: #a5d8ff }
.card h3 small { font-weight: 400; opacity: .6; margin-left: 8px }
.wide { grid-column: span 2 }
.full { grid-column: 1 / -1 }
.chart { height: 280px }
.chart.tall { height: 420px }
.chart.huge { height: 560px }
.err { color: #ff8787 }
@media (max-width: 1000px) { .grid { grid-template-columns: 1fr } .wide { grid-column: auto } }
</style>
