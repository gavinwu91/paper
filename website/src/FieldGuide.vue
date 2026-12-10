<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { requestJson } from './api.js'
import { products, productPath } from './catalog.js'
defineEmits(['pick'])
const sections = ['旧包装找纸','物业巡楼','实物档案','采购故事','第一次合作']
const current = defineModel({ type:Number, default:0 })
const labels = [
  ['层数','看“层”或“ply”。一抽可以包含多层，层数和抽数要分开记。'],
  ['每包抽数','找“抽/包”。只写“张”的包装，先照原文记录，留给销售核对。'],
  ['单张尺寸','照抄长、宽和单位，并注明是展开尺寸还是折后尺寸。'],
  ['每箱包数','在外箱找“包/箱”；有中包时，记录每提包数和每箱提数。'],
]
const field = ref(0)
const values = reactive(['','','',''])
const spec = computed(()=>labels.map(([name],i)=>values[i].trim() ? name+' '+values[i].trim() : '').filter(Boolean).join('、'))
const stops = [
  ['一层大堂','接待台','先看纸盒开口和盒内净尺寸，记录正在使用的抽纸是盒装还是软包。','facial-tissues'],
  ['标准层','公共洗手间','打开纸架，记录纸芯内径、整卷外径和卷宽；擦手纸另记折后尺寸和折叠方式。','jumbo-roll'],
  ['地下保洁库','补货架','抄下外箱装量，分开登记整箱和拆零库存。核对送货楼栋、楼层及交接时段。','hand-towels'],
]
const stop = ref(0)
const entries = ref([])
onMounted(async()=>{try { entries.value = await requestJson('public/guides') } catch { /* Offline guides remain readable. */ }})
const stock = computed(()=>entries.value.filter(e=>e.slot.startsWith('product-')))
const story = computed(()=>entries.value.find(e=>e.slot==='story'))
const terms = computed(()=>entries.value.find(e=>e.slot==='cooperation'))
</script>
<template>
<section id="field-guide" class="section handbook"><div class="wrap">
  <p class="eyebrow">现场采购手册</p><h2>从手边的一包纸开始</h2>
  <div class="chapters" aria-label="手册章节"><button v-for="(name,i) in sections" :key="name" :aria-pressed="current===i" @click="current=i">{{name}}</button></div>
  <div v-if="current===0" class="spread">
    <figure class="pack"><img src="/images/supply-carton.webp" alt="打开的纸箱与抽纸包装概念图" loading="lazy">
      <figcaption>包装读法示意 · 非在售型号</figcaption>
      <div class="label-card"><strong>抽纸外箱标签</strong><div class="chips"><button v-for="([name],i) in labels" :key="name" :aria-pressed="field===i" @click="field=i">{{name}}</button></div></div>
    </figure>
    <article><h3>找找包装上的「{{labels[field][0]}}」</h3><p>{{labels[field][1]}}</p><label>{{labels[field][0]}}原文<input v-model="values[field]" maxlength="26" placeholder="按手中包装填写"></label><p v-if="spec">已记录：{{spec}}</p><a v-if="spec" class="button primary" href="#inquiry" @click="$emit('pick','facial-tissues',spec)">带入抽纸询价</a></article>
  </div>
  <div v-else-if="current===1" class="spread">
    <div class="floorplan"><strong>物业巡楼路线</strong><button v-for="(s,i) in stops" :key="s[0]" :aria-pressed="stop===i" @click="stop=i">{{s[0]}} · {{s[1]}}</button></div>
    <article><figure class="station"><img :src="'/images/'+stops[stop][3]+'.webp'" :alt="stops[stop][1]+'用纸品类示意'" loading="lazy"><figcaption>{{['看盒内净尺寸与出纸口','量整卷外径、纸芯内径和卷宽','读外箱装量，分开统计整箱与拆零'][stop]}}</figcaption></figure><h3>{{stops[stop][1]}}要记什么？</h3><p>{{stops[stop][2]}}</p><a class="text-link" :href="productPath(stops[stop][3])">查看对应纸品 →</a></article>
  </div>
  <div v-else-if="current===2">
    <div v-if="stock.length" class="stock"><article v-for="p in stock" :key="p.slot"><img :src="p.image" :alt="p.title+'实物照片'" loading="lazy"><h3>{{p.title}}</h3><p class="lines">{{p.body}}</p><a class="text-link" href="#inquiry" @click="$emit('pick',p.category,p.title)">按此款询价 →</a></article></div>
    <article v-else><h3>手中有要替换的纸品？</h3><p>实物档案待发布。先从最常核对的三类纸品开始，比对现用包装和纸架。</p><div class="chips"><a v-for="id in ['facial-tissues','jumbo-roll','hand-towels']" :key="id" :href="productPath(id)">{{products.find(p=>p.id===id).name}}选型 →</a></div></article>
  </div>
  <article v-else-if="current===3"><h3>{{story?.title || '从线下供货，到网上选纸'}}</h3><p class="lines">{{story?.body || '我们家做纸品生意二十多年，过去的客户有酒店、学校、饭店和购物中心。今天把这门生意搬到网上，我们选择从一张采购清单开始：让客房、餐桌、洗手间的需求都能写清楚，再谈具体供货。'}}</p></article>
  <article v-else><h3>第一次询价，带上这三样就能聊</h3><ol><li>现用包装或纸架上的型号、尺寸，把不确定的字段留空。</li><li>预计用量和单位，例如每月几箱，注明每箱装多少。</li><li>收货区域、希望到货的日期，以及电话或邮箱。</li></ol><h4>{{terms?.title || '需要看样、分送或开票？'}}</h4><p class="lines">{{terms?.body || '在备注写清样品品类、各收货点分配数量或开票需求。样品安排、税费、运费和交付时间随本次询价确认。'}}</p><a class="button primary" href="#inquiry">填写首次询价</a></article>
</div></section>
</template>
<style scoped>
.handbook{background:#eef2f3}.chapters,.chips{display:flex;gap:8px;flex-wrap:wrap;margin:20px 0}.chapters button,.chips button,.chips a,.floorplan button{border:1px solid #aab9c7;border-radius:6px;background:white;padding:10px 14px;color:#172c45}.handbook button[aria-pressed=true]{background:#133c65;color:white}
.spread{display:grid;grid-template-columns:1fr 1fr;gap:24px}.handbook article,.floorplan{background:white;border-radius:12px;padding:clamp(20px,4vw,52px)}.handbook article p,.handbook ol{margin:15px 0;line-height:1.8}.handbook label{display:grid;gap:6px}.handbook input{padding:10px;border:1px solid #a5b8ca;border-radius:5px}.pack{margin:0;position:relative;background:#09182a;min-height:340px;overflow:hidden;border-radius:12px}.pack img{width:100%;height:100%;position:absolute;object-fit:cover}.pack figcaption{position:absolute;top:12px;left:12px;background:#122337df;color:white;padding:4px 8px;font-size:.75rem}.label-card{position:absolute;bottom:12px;left:12px;right:12px;padding:10px 14px;background:#fffffff2;border-radius:8px}.label-card .chips{margin:8px 0 0}.chips button{padding:6px 9px}.floorplan{display:grid;gap:12px;background:#142b44;color:white}.floorplan button{text-align:left;border-left:4px solid #a3bcce}.stock{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr));gap:12px}.stock img{max-height:220px;object-fit:contain}.lines{white-space:pre-line}.station{display:flex;align-items:center;gap:12px;margin:0 0 16px;background:#eef4fa;border-radius:8px;overflow:hidden}.station img{width:96px;height:100px;object-fit:cover}.station figcaption{font-size:.85rem;padding-right:10px}@media(max-width:700px){.spread{grid-template-columns:1fr}.pack{min-height:290px}}
</style>
