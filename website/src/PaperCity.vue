<script setup>
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { places, neighborhoods } from './city.js'
import { products, productPath } from './catalog.js'
import UsageEstimate from './UsageEstimate.vue'

defineEmits(['choose','tour'])
const story = ref(null)
const active = ref(places[0])
const district = ref(neighborhoods[0])
const street = ref(null)
let gsap
let transition
watch([district, active], ([area], [previous]) => {
  if (!gsap || !street.value || preference.matches) return
  transition?.revert()
  transition = gsap.context(() => {
    const timeline = gsap.timeline({defaults:{ease:'power2.out'}})
    if (area !== previous) {
      timeline.from('.street-map img', {clipPath:'inset(0 98% 0 0 round 12px)',duration:.65},0)
      timeline.from('.street-map button', {opacity:0, duration:.34, stagger:.07},.18)
    }
    timeline.from('.place-info > :not(details)', {opacity:.2, y:12, duration:.38, stagger:.055}, area !== previous ? .18 : 0)
  },street.value)
}, {flush:'post'})
function enterDistrict(area) {
  district.value = area
  active.value = area.places[0]
}
const step = ref(2)
let frame = 0
let preference
function paint() {
  frame = 0
  const el = story.value
  const sticky = el.firstElementChild
  const bounds = el.getBoundingClientRect()
  const fixedTop = parseFloat(getComputedStyle(sticky).top) || 0
  const progress = preference.matches ? 1 : Math.max(0, Math.min(1,(fixedTop-bounds.top)/Math.max(1,bounds.height-sticky.offsetHeight)))
  const sheet = Math.min(1,progress*2.8)
  const town = Math.min(1,Math.max(0,(progress-.32)/.56))
  el.style.setProperty('--sheet',sheet)
  el.style.setProperty('--town',town)
  step.value = progress < .17 ? 0 : progress < .70 ? 1 : 2
}
function queue() { if (!frame) frame = requestAnimationFrame(paint) }
onMounted(()=>{
  preference = matchMedia('(prefers-reduced-motion: reduce)')
  import('gsap').then(module => { if (street.value) gsap = module.gsap }).catch(() => {})
  paint()
  window.addEventListener('scroll',queue,{passive:true})
  window.addEventListener('resize',queue)
  preference.addEventListener('change',queue)
})
onUnmounted(()=>{
  transition?.revert()
  cancelAnimationFrame(frame)
  window.removeEventListener('scroll',queue)
  window.removeEventListener('resize',queue)
  preference?.removeEventListener('change',queue)
})
</script>
<template>
  <section ref="story" class="city-story" aria-labelledby="city-title">
    <div class="city-screen">
      <div class="city-heading"><p>海盛鼎铭 · 北京</p><h1 id="city-title">一张纸，<br>展开一座城。</h1>
        <p>{{ ['向下滚动，从一道纸边开始。','纸面铺开，一条街有了轮廓。','窗亮了。选一个地方，看看纸用在哪里。'][step] }}</p>
        <a href="#city-places">直接探索街区 ↓</a>
      </div>
      <div class="city-stage" aria-hidden="true"><div class="unrolling-sheet"></div><img src="/images/paper-city.webp" alt="" fetchpriority="high"></div>
    </div>
  </section>
  <section id="city-places" class="city-places" aria-labelledby="street-title">
    <div class="wrap"><p class="eyebrow">场景选纸</p><h2 id="street-title">走进街区</h2>
      <div class="district-switch" role="group" aria-label="切换街区"><button v-for="area in neighborhoods" :key="area.name" :aria-pressed="district.name===area.name" @click="enterDistrict(area)">{{area.name}}</button></div>
      <div ref="street" class="street-layout">
        <div class="street-map"><img :src="'/images/'+district.image+'.webp'" :alt="district.alt" width="1536" height="1024">
          <button v-for="p in district.places" :key="p.name" :style="{left:p.x+'%',top:p.y+'%'}" :aria-pressed="active.name===p.name" @click="active=p">{{p.name}}</button>
        </div>
        <article class="place-info" aria-live="polite"><p class="eyebrow">{{active.name}}</p><h3>{{active.spot}}</h3><p>{{active.text}}</p>
          <a v-if="active.name === '楼宇物业'" href="#field-guide" @click="$emit('tour')">进入保洁库 · 看物业巡楼图解 →</a>
          <div class="tags"><a v-for="id in active.ids" :key="id" :href="productPath(id)">{{products.find(p=>p.id===id)?.name}} ↗</a></div>
          <a class="button primary" href="#inquiry" @click="$emit('choose',active)">按此场景询价 →</a>
          <UsageEstimate :key="active.name" :place="active" @estimate="(place, estimate) => $emit('choose', place, estimate)" />
        </article>
      </div><small>原创纸艺概念图 · 场景示意</small>
    </div>
  </section>
</template>
<style scoped>
.district-switch{display:flex;flex-wrap:wrap;gap:8px;margin-top:22px}.district-switch button{border-radius:24px;border:1px solid #698099;background:transparent;color:#fff;padding:9px 16px}.district-switch button[aria-pressed=true]{background:#eaf2fc;color:#10243f}.street-map img{height:auto}
.city-story{background:#091426;color:white;--sheet:1;--town:1;min-height:195svh}
.city-screen{height:calc(100svh - 74px);min-height:440px;position:sticky;top:74px;overflow:hidden;isolation:isolate;background:radial-gradient(ellipse at 72% 68%,#173554,#091426 65%)}
.city-heading{position:relative;z-index:2;padding:clamp(30px,6vw,100px) 6vw;pointer-events:none}
.city-heading h1{font-size:clamp(50px,7vw,108px);line-height:1.05;letter-spacing:-.06em}
.city-heading p{color:#c1d5ed;margin:0 0 14px}.city-heading h1+p{margin:20px 0 8px}
.city-heading a{color:#c2e5ff;pointer-events:auto;text-decoration:underline;text-underline-offset:5px}
.city-stage{position:absolute;inset:0 0 0 28%;perspective:850px}
.city-stage img{position:absolute;width:100%;height:100%;object-fit:contain;opacity:var(--town);transform-origin:50% 74%;transform:rotateX(calc(60deg - var(--town)*60deg)) translateY(calc(12% - var(--town)*12%));mask-image:linear-gradient(90deg,transparent,#000 15%)}
.unrolling-sheet{position:absolute;left:12%;right:6%;top:56%;height:32%;border-radius:5% 22% 12% 2%;background:linear-gradient(140deg,#fff,#b4cadc 55%,#fefefe 58%,#9eafc5);transform-origin:0 50%;transform:rotate(-9deg) rotateX(57deg) scaleY(calc(.016 + var(--sheet)*.984));opacity:calc(1 - var(--town));box-shadow:0 12px 30px #071020}
.city-places{padding:70px 0;background:#091426;color:white;scroll-margin-top:72px}.city-places .eyebrow{color:#add3ff}
.street-layout{margin-top:24px;display:grid;grid-template-columns:1.65fr 1fr;align-items:center;gap:clamp(18px,3vw,52px)}
.street-map{position:relative}.street-map img{width:100%;border-radius:12px}.street-map button{position:absolute;transform:translate(-50%,-50%);background:#0b2037df;color:white;border:1px solid #cbdbea;border-radius:30px;min-height:36px;padding:4px 12px}.street-map button[aria-pressed=true]{background:#ffe1ac;color:#342511;box-shadow:0 0 20px #ffc87660}
.place-info h3{font-size:clamp(25px,3vw,44px)}.place-info>p:not(.eyebrow){margin-top:16px;color:#d3e1f3}.city-places small{color:#acbfd3}
@media(max-width:700px){.city-screen{top:62px;height:calc(100svh - 62px)}.city-stage{inset:33% -4% 0}.city-heading{padding:28px 20px}.city-heading h1{font-size:clamp(44px,11vw,66px)}.street-layout{grid-template-columns:1fr}.city-places small{display:block;margin-top:18px}.city-places{padding:44px 0}.street-map button{padding:3px 8px}}
@media(prefers-reduced-motion:reduce){.city-story{min-height:auto}.city-screen{position:relative;top:0}.city-stage img{transform:none}}
</style>
