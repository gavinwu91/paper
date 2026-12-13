import { api, save } from './api'

export const CATEGORIES: Record<string, { label: string; color: string }> = {
  hotel: { label: '酒店民宿', color: '#ff6b6b' },
  resort: { label: '度假村', color: '#ff9f43' },
  property: { label: '物业', color: '#4dabf7' },
  cleaning: { label: '保洁', color: '#20c997' },
  office: { label: '写字楼', color: '#845ef7' },
  mall: { label: '商业综合体', color: '#f06595' },
  restaurant: { label: '餐饮', color: '#fcc419' },
  medical: { label: '医疗', color: '#12b886' },
  school: { label: '学校', color: '#339af0' },
  eldercare: { label: '养老', color: '#94d82d' },
  gov: { label: '机关', color: '#adb5bd' },
  leisure: { label: '休闲', color: '#e599f7' },
  other: { label: '其他', color: '#868e96' },
}
export const catLabel = (c?: string) => CATEGORIES[c ?? '']?.label ?? c ?? ''
export const catColor = (c?: string) => CATEGORIES[c ?? '']?.color ?? '#868e96'

export const DISTRICTS = ['东城区', '西城区', '朝阳区', '丰台区', '石景山区', '海淀区', '门头沟区', '房山区',
  '通州区', '顺义区', '昌平区', '大兴区', '怀柔区', '平谷区', '密云区', '延庆区']
export const CHANNELS = ['电话', '微信', '拜访', '短信', '其他']
export const RESULTS = ['未接通', '有意向', '无需求', '要求勿扰', '其他']

/** 地图点位：[id, lng, lat, category, score, 有座机, status] */
export type Point = [number, number, number, string, number, number, string]

export interface Lead {
  ID: number; NAME: string; BRAND?: string; CATEGORY: string; SUB_CATEGORY?: string; DISTRICT?: string
  ADDRESS?: string; PHONE?: string; CHAIN_SIZE?: number; SCORE: number; STATUS: string; LNG?: number; LAT?: number
  WEBSITE?: string; SCALE_NOTE?: string; VERIFIED_AT?: string; DIST?: number
}
export interface LeadContact { ID: number; CONTACT_TYPE: string; CONTACT_VALUE: string; PURPOSE: string; IS_PERSONAL: boolean; SOURCE_URL?: string; DO_NOT_CONTACT: boolean }
export interface LeadDetail {
  lead: Lead
  contacts: LeadContact[]
  sources: { SOURCE: string; SOURCE_REF: string; URL?: string; FETCHED_AT: string }[]
  tenders: { ID: number; URL: string; TITLE: string; NOTICE_TYPE: string; BUDGET?: number; AMOUNT?: number; WINNER?: string; PUBLISH_DATE: string; CONTRACT_END_DATE?: string }[]
  activities: { ID: number; CHANNEL: string; RESULT: string; NOTE?: string; NEXT_DATE?: string; CREATED_AT: string; AGENT: string }[]
  brandStores: { ID: number; NAME: string; DISTRICT?: string; SCORE: number }[]
  managedBy: { ID: number; NAME: string; BRAND?: string; PHONE?: string; SCORE: number; METHOD: string; CONFIDENCE: number; DISTANCE_M?: number; VERIFIED: boolean }[]
  manages: { ID: number; NAME: string; DISTRICT?: string; SCORE: number; METHOD: string; CONFIDENCE: number; DISTANCE_M?: number; VERIFIED: boolean }[]
}
export const METHOD_LABEL: Record<string, string> = { address: '物业地址在楼内', name: '物业名称含楼名', nearby: '距离很近（推测）', manual: '人工确认' }
export interface LeadFilter { category?: string; district?: string; minScore?: number; q?: string; hasPhone?: boolean; status?: string }

export function query(f: LeadFilter, extra: Record<string, string | number> = {}) {
  const p = new URLSearchParams()
  Object.entries({ ...f, ...extra }).forEach(([k, v]) => {
    if (v !== undefined && v !== '' && v !== false && v !== null) p.set(k, String(v))
  })
  return p.toString()
}
export const fetchPoints = (f: LeadFilter) => api<Point[]>('leads/points?' + query(f))
export const fetchLeads = (f: LeadFilter, page: number, size = 50) =>
  api<{ total: number; items: Lead[] }>('leads?' + query(f, { page, size }))
export const fetchBrief = (ids: number[]) =>
  ids.length ? api<Lead[]>('leads/brief?ids=' + ids.slice(0, 200).join(',')) : Promise.resolve([] as Lead[])
export const fetchLead = (id: number) => api<LeadDetail>('leads/' + id)
export const fetchNearby = (lng: number, lat: number, exclude: number, radius = 2000, minScore = 40, limit = 12) =>
  api<Lead[]>('leads/nearby?' + query({}, { lng, lat, exclude, radius, minScore, limit }))
export const addActivity = (id: number, body: { channel: string; result: string; note?: string; nextDate?: string | null }) =>
  save('leads/' + id + '/activities', body)

/** 手机号默认打码：疑似个人信息，只在需要拨打时点开。 */
export const mask = (v: string) => v.replace(/^(\d{3})\d{4}(\d{4})$/, '$1****$2')

export function distanceM(a: [number, number], b: [number, number]) {
  const r = 6371008.8, toRad = Math.PI / 180
  const dLat = (b[1] - a[1]) * toRad, dLng = (b[0] - a[0]) * toRad
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(a[1] * toRad) * Math.cos(b[1] * toRad) * Math.sin(dLng / 2) ** 2
  return 2 * r * Math.asin(Math.sqrt(h))
}

/** 拜访路线：从起点出发，每次去最近的下一家（最近邻），返回顺序和总里程。 */
export function planRoute<T extends { LNG?: number; LAT?: number }>(start: [number, number], stops: T[]) {
  const rest = stops.filter(s => s.LNG != null && s.LAT != null)
  const order: T[] = []
  let cur = start, total = 0
  while (rest.length) {
    let best = 0, bestD = Infinity
    rest.forEach((s, i) => { const d = distanceM(cur, [s.LNG!, s.LAT!]); if (d < bestD) { bestD = d; best = i } })
    const next = rest.splice(best, 1)[0]
    order.push(next); total += bestD; cur = [next.LNG!, next.LAT!]
  }
  return { order, total }
}

export const money = (v?: number) => v == null ? '' : v >= 10000 ? (v / 10000).toFixed(1) + ' 万' : v.toFixed(0) + ' 元'
