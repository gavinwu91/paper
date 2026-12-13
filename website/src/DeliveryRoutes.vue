<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue'
import { RotateCw } from 'lucide-vue-next'
import { districts } from './catalog.js'
// DataV GeoAtlas 110000_full.json. Projected into a 760 × 590 illustration.
// x = 380 + 310(lon - 116.42), y = 290 - 320(lat - 40.26).
import shapes from './beijing-shapes.json'

const props = defineProps({ selected: String, revision: Number })
defineEmits(['select'])
const frame = ref(null)
const hovering = ref('')
const play = ref(0)
const allRoutes = ref(true)
let observer
const hub = '通州'
const [ox, oy] = shapes[hub].point
const offsets = {
  海淀: [-35,-13], 朝阳: [24,-18], 丰台: [-24,23], 石景山: [-46,7],
  东城: [28,41], 西城: [-5,-58], 大兴: [0,30],
}
const routes = districts.filter(d => d.name !== hub).map(({name}, i) => {
  const { point:[x,y], path } = shapes[name]
  const [dx,dy] = offsets[name] || [0, -22]
  const distance = Math.hypot(x-ox, y-oy)
  const bend = Math.min(122, distance * .43)
  const curve = 'M' + ox + ',' + oy + ' Q' + ((ox+x)/2 + (oy-y)*.29) + ',' + (Math.min(y,oy)-bend) + ' ' + x + ',' + y
  return {name,x,y,path,curve,dx,dy,delay:(i%3)*.62 + Math.floor(i/3)*.13, duration:.62+distance/380}
})
function replay(all = true) {
  allRoutes.value = all
  play.value++
}
watch(() => props.revision, () => replay(props.selected === hub))
onMounted(() => {
  observer = new IntersectionObserver(([entry]) => {
    if (entry.isIntersecting) {
      replay()
      observer.disconnect()
    }
  }, {threshold:.55})
  observer.observe(frame.value)
})
onUnmounted(() => observer?.disconnect())
</script>

<template>
  <div ref="frame" class="network">
    <button class="replay" @click="replay()"><RotateCw :size="15"/>重播飞线</button>
    <svg viewBox="0 0 760 590" aria-hidden="true" @mouseleave="hovering=''">
      <defs>
        <linearGradient id="land" x2=".25" y2="1">
          <stop stop-color="#287bef"/><stop offset="1" stop-color="#0b409d"/>
        </linearGradient>
        <radialGradient id="glow">
          <stop stop-color="#89fdff" stop-opacity=".55"/><stop offset="1" stop-color="#3bdcff" stop-opacity="0"/>
        </radialGradient>
      </defs>
      <g fill="none" stroke="#67bbff" stroke-opacity=".16">
        <ellipse v-for="r in [120,220,320,420,520]" :key="r" :cx="ox" :cy="oy" :rx="r" :ry="r*.8"/>
      </g>
      <g transform="translate(0 10)" fill="#072964" stroke="#2c84eb">
        <path v-for="d in districts" :key="d.name" :d="shapes[d.name].path"/>
      </g>
      <g class="land">
        <path v-for="d in districts" :key="d.name" :d="shapes[d.name].path"
          :class="{ lit: d.name === (hovering || selected) }"
          @mouseenter="hovering=d.name" @mouseleave="hovering=''" @click="$emit('select',d)">
          <title>{{ d.name }}区</title>
        </path>
      </g>
      <g class="art">
        <circle :cx="ox" :cy="oy" r="64" fill="url(#glow)"/>
        <g v-for="r in routes" :key="r.name" :class="{focus:r.name===(hovering||selected)}">
          <path class="arc" :d="r.curve"/>
        </g>
        <g v-if="play" :key="play">
          <g v-for="r in routes.filter(r => allRoutes || selected===r.name)" :key="r.name"
            :style="{'--lag': (allRoutes ? r.delay : 0)+'s','--time':r.duration+'s'}">
            <path class="trail" pathLength="100" :d="r.curve"/>
            <path class="spark" pathLength="100" :d="r.curve"/>
            <circle class="arrival" :cx="r.x" :cy="r.y" r="5"/>
          </g>
        </g>
      </g>
      <g v-for="r in routes" :key="r.name" class="pin" :class="{focus:r.name===(hovering||selected)}"
        @click="$emit('select',districts.find(d=>d.name===r.name))" @mouseenter="hovering=r.name" @mouseleave="hovering=''">
        <path v-if="Math.abs(r.dx)>20 || Math.abs(r.dy)>32" :d="'M'+r.x+','+r.y+' l'+r.dx*.8+','+r.dy*.72" stroke="#bce5ff" fill="none"/>
        <circle :cx="r.x" :cy="r.y" r="5"/>
        <text :x="r.x+r.dx" :y="r.y+r.dy">{{ r.name }}</text>
      </g>
      <g class="art" :transform="'translate('+ox+' '+oy+')'">
        <circle r="16" fill="#ffca68" fill-opacity=".25" stroke="#ffdd84"/>
        <circle r="8" fill="#ffdd84" stroke="white" stroke-width="2"/>
        <rect x="18" y="-15" width="104" height="34" rx="17" fill="#ffdf92"/>
        <text x="70" y="3" style="fill:#142e52;stroke:none;font-size:18px">通州出发</text>
      </g>
    </svg>
    <small>配送示意 · 非实际行驶路线</small>
  </div>
</template>

<style scoped>
.network {
  display:grid; align-items:center; position:relative; isolation:isolate;
  background:radial-gradient(ellipse at 58% 60%,#124ba1,#061d50 77%);
}
.network::before {
  content:''; position:absolute; inset:0; z-index:-1;
  background:radial-gradient(#82baff44 1px,transparent 1.2px) center / 15px 15px;
}
.network > svg { width:100%; display:block; }
.art { pointer-events:none; }
.land path { fill:url(#land); stroke:#69abef; stroke-width:1.2; cursor:pointer; }
.land .lit { fill:#1c96da; stroke:#94f7ff; }
.arc,.trail,.spark { fill:none; stroke:#8eeaff; stroke-width:1.6; stroke-linecap:round; }
.arc { opacity:.56; }
.focus .arc { stroke:#ffe296; stroke-width:3; opacity:1; }
.pin { cursor:pointer; }
.pin circle { fill:#eeffff; stroke:#4fdcff; stroke-width:2; }
text { text-anchor:middle; dominant-baseline:central; font-size:18px; font-weight:650; fill:white; paint-order:stroke; stroke:#0d377d; stroke-width:4px; stroke-linejoin:round; }
.focus circle,.focus text { fill:#ffdf83; }
.focus circle { stroke:white; r:7px; }
.replay,small { position:absolute; left:16px; color:#c9e6ff; font-size:.76rem; }
.replay { white-space:nowrap; bottom:16px; display:flex; gap:6px; padding:9px 12px; align-items:center; background:#13346b; border-radius:40px; border:1px solid #93ccff66; }
.replay:hover { background:#194888; }
small { bottom:20px; right:16px; left:auto; pointer-events:none; }
@media(max-width:1000px) {
  .network { padding:42px 0; }
  text { font-size:23px; }
  small { font-size:.67rem; }
}
@media(prefers-reduced-motion:no-preference) {
  .trail,.spark { animation: fly var(--time) var(--lag) cubic-bezier(.36,.1,.4,1) both; }
  .trail { stroke:#61faff; stroke-dasharray:16 120; stroke-width:3; }
  .spark { animation-name:head; stroke:white; stroke-dasharray:.1 136; stroke-width:6; filter:drop-shadow(0 0 5px #5ff); }
  @keyframes head { from {stroke-dashoffset:0;opacity:0} 6%,96% {opacity:1} to {stroke-dashoffset:-100;opacity:0} }
  @keyframes fly { from {stroke-dashoffset:16;opacity:0} 12%,85% {opacity:1} to {stroke-dashoffset:-100;opacity:0} }
  .arrival { stroke:#a3ffff; stroke-width:2; fill:none; animation:ping .64s calc(var(--lag) + var(--time)) ease-out both; }
  @keyframes ping { from {r:5px;opacity:0} 8% {opacity:1} to {r:28px;opacity:0} }
}
@media(prefers-reduced-motion:reduce) { .replay,.art path:not(.arc),.arrival { display:none; } }
</style>
