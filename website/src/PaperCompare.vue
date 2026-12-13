<script setup>
import { computed, ref } from 'vue'
import { Columns2, Check, Plus, X } from 'lucide-vue-next'
import { products, productPath } from './catalog.js'

const props = defineProps({ first: Object, selected: Array, inquiry: String })
defineEmits(['toggle'])
const panel = ref(null)
const pair = ref([])
const papers = computed(() => pair.value.map(id => products.find(p => p.id === id)))
function open() {
  const left = props.first || products[0]
  const right = products.find(p => p !== left && p.category === left.category) || products.find(p => p !== left)
  pair.value = [left.id, right.id]
  panel.value.showModal()
}
</script>

<template>
  <button class="compare" type="button" aria-haspopup="dialog" @click="open"><Columns2 :size="18"/>对比纸品</button>
  <dialog ref="panel" aria-labelledby="compare-title" @click.self="panel.close()">
    <div class="inside">
      <header><h2 id="compare-title">两种纸，怎么选？</h2><button autofocus aria-label="关闭对比" @click="panel.close()"><X/></button></header>
      <div class="pair">
        <article v-for="(paper,i) in papers" :key="i">
          <select v-model="pair[i]" :aria-label="i ? '右侧纸品' : '左侧纸品'">
            <option v-for="p in products" :key="p.id" :value="p.id" :disabled="p.id === pair[1-i]">{{ p.name }}</option>
          </select>
          <a :href="productPath(paper.id)" :key="paper.id" :aria-label="'查看'+paper.name+'详情'">
            <img :src="'/images/'+paper.id+'.webp'" alt="">
          </a>
          <p>{{ paper.intro }}</p>
          <div><strong>采购前核对</strong><p>{{ paper.checks }}</p></div>
          <button type="button" class="pick" :aria-pressed="selected.includes(paper.id)" :aria-label="paper.name+'加入清单'" @click="$emit('toggle',paper.id)">
            <Check v-if="selected.includes(paper.id)" :size="16"/><Plus v-else :size="16"/>
            {{ selected.includes(paper.id) ? '已选' : '加入清单' }}
          </button>
        </article>
      </div>
      <footer><small>图片为品类示意</small><a :href="inquiry" @click="panel.close()">查看清单（{{ selected.length }}）→</a></footer>
    </div>
  </dialog>
</template>

<style scoped>
.compare, .inside button { display:inline-flex; align-items:center; justify-content:center; gap:6px; min-height:44px; border:none; color:#104aaf; background:#e6f1ff; padding:0 14px; border-radius:9px; font-weight:650; }
.compare { margin-left:auto; font-size:.92rem; }
.compare:hover,.inside button:hover { background:#cee4ff; }
dialog { padding:0; border:0; border-radius:20px; width:min(656px,94vw); max-height:90dvh; color:#10294f; overscroll-behavior:contain; }
dialog::backdrop { background:#031733a8; backdrop-filter:blur(7px); }
:global(html:has(dialog[open])) { overflow:hidden; }
.inside { padding:clamp(16px,4vw,32px); }
header,footer { display:flex; align-items:center; justify-content:space-between; gap:8px; }
header h2 { font-size:clamp(1.32rem,4vw,2rem); }
header button { padding:0 10px!important; }
.pair { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:clamp(12px,3vw,24px); margin:18px 0; }
article { display:grid; grid-row:span 5; grid-template-rows:subgrid; gap:12px; font-size:clamp(.85rem,2vw,1rem); }
select { width:100%; padding:10px; border:1px solid #bdd1eb; border-radius:8px; background:white; color:#12396c; font-weight:700; }
img { width:100%; height:clamp(95px,23vh,210px); object-fit:cover; border-radius:10px; }
.inside .pick[aria-pressed=true] { background:#1559de; color:white; }
footer { border-top:1px solid #dae4f3; padding-top:16px; color:#536682; }
footer a { color:#104aaf; font-weight:700; }
@media(prefers-reduced-motion:no-preference) {
  dialog[open] { animation: sheet-in .42s var(--motion-ease); }
  @keyframes sheet-in { from { opacity:0; transform:translateY(32px) scale(.965); } }
  article a { animation: page-in .48s var(--motion-ease); transform-origin:left; }
  @keyframes page-in { from { opacity:.35; transform:perspective(700px) rotateY(32deg); } }
}
</style>
