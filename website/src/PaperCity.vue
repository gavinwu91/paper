<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { neighborhoods, places } from './city.js'
import { products, productPath } from './catalog.js'
import PaperModel from './PaperModel.vue'
import UsageEstimate from './UsageEstimate.vue'

defineEmits(['choose', 'tour'])
const city = ref(null)
const backdrop = ref(null)
const active = ref(0)
const stops = neighborhoods.flatMap(area => area.places.map(place => ({
  ...place, area: area.name, image: area.image,
})))
const productNames = Object.fromEntries(products.map(p => [p.id, p.name]))
let chapters = []
let frame = 0
let observer
let motion

function draw() {
  frame = 0
  const bounds = city.value.getBoundingClientRect()
  if (bounds.bottom < 0 || bounds.top > innerHeight) return
  const cover = city.value.firstElementChild
  if (!motion.matches && bounds.top > -cover.offsetHeight) {
    cover.style.setProperty('--open', Math.min(1, Math.max(0, -bounds.top / cover.offsetHeight)))
  }
  const anchor = innerHeight * .55
  const centers = chapters.map(chapter => {
    const box = chapter.getBoundingClientRect()
    return box.top + box.height / 2
  })
  const next = centers.findIndex(center => center > anchor)
  const end = next < 0 ? centers.length - 1 : next
  const start = Math.max(0, end - 1)
  const fraction = start === end ? 0 : Math.min(1, (anchor - centers[start]) / (centers[end] - centers[start]))
  const current = fraction < .5 ? start : end
  active.value = current
  if (motion.matches) return

  city.value.style.setProperty('--journey', (start + fraction) / (stops.length - 1))
  // Hold each point briefly, then ease the camera toward the next one.
  const t = Math.max(0, Math.min(1, (fraction - .18) / .64))
  const ease = t * t * (3 - 2 * t)
  const from = stops[start]
  const to = stops[end]
  const blend = (a, b) => a + (b - a) * ease
  const stage = backdrop.value.style
  stage.setProperty('--x', blend(from.x, to.x) + '%')
  stage.setProperty('--y', blend(from.y, to.y) + '%')
  stage.setProperty('--zoom', 1.38 - .24 * Math.sin(ease * Math.PI))
  stage.setProperty('--mix', blend(Number(from.image === neighborhoods[1].image), Number(to.image === neighborhoods[1].image)))
}

function schedule() {
  if (!frame) frame = requestAnimationFrame(draw)
}
onMounted(() => {
  motion = matchMedia('(prefers-reduced-motion: reduce)')
  chapters = Array.from(city.value.querySelectorAll('.scene'))
  city.value.classList.add('interactive')
  draw()
  observer = new ResizeObserver(schedule)
  observer.observe(city.value)
  window.addEventListener('scroll', schedule, { passive: true })
  window.addEventListener('resize', schedule)
  motion.addEventListener('change', schedule)
})
onUnmounted(() => {
  observer?.disconnect()
  cancelAnimationFrame(frame)
  window.removeEventListener('scroll', schedule)
  window.removeEventListener('resize', schedule)
  motion?.removeEventListener('change', schedule)
})
</script>

<template>
  <section ref="city" class="paper-city" aria-labelledby="city-title">
    <header class="cover" data-pointer-motion>
      <PaperModel/>
      <div class="wrap cover-copy">
        <p>海盛鼎铭 · 北京商用生活用纸供应</p>
        <h1 id="city-title">一张纸，<br><em>展开一座城。</em></h1>
        <a href="#city-places">向下展开街区 ↓</a>
      </div>
    </header>
    <div id="city-places" class="street">
      <div ref="backdrop" class="backdrop" aria-hidden="true">
        <img v-for="area in neighborhoods" :key="area.image" :src="'/images/' + area.image + '.webp'" alt="">
      </div>
      <div class="itinerary" role="navigation" aria-label="跳转到用纸场景">
        <a v-for="(place, i) in places" :key="place.name" :href="'#city-stop-' + i"
           :aria-current="active === i ? 'location' : undefined">{{ place.name }}</a>
      </div>
      <article v-for="(place, i) in stops" :id="'city-stop-' + i" :key="place.name" class="scene"
               :style="{ '--street-image': 'url(/images/' + place.image + '.webp)' }">
        <div class="scene-copy" data-reveal>
          <p class="kicker">{{ place.area }} / {{ place.name }}</p>
          <h2>{{ place.spot }}</h2>
          <p>{{ place.text }}</p>
          <div class="paper-links">
            <a v-for="id in place.ids" :key="id" :href="productPath(id)">{{ productNames[id] }} ↗</a>
          </div>
          <a class="button primary" href="#inquiry" @click="$emit('choose', place)">按此场景询价 →</a>
          <template v-if="place.name === '楼宇物业'">
            <a class="tour" href="#field-guide" @click="$emit('tour')">看物业巡楼图解 →</a>
            <a class="tour" href="/solutions/property/">打开物业用纸方案 →</a>
          </template>
          <UsageEstimate :place="place" @estimate="(chosen, estimate) => $emit('choose', chosen, estimate)" />
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped>
.paper-city { --head: 75px; background: #071c39; color: white; }
.cover { position: relative; isolation: isolate; display: grid; align-items: center; min-height: calc(100svh - var(--head)); overflow: hidden; }
.cover {
  background: radial-gradient(ellipse at 75% 46%, #b4ddff, transparent 48%), linear-gradient(125deg,#063995,#1971ed 70%,#90ceff);
}
.cover::before {
  content:''; position:absolute; inset:0; pointer-events:none;
  background: radial-gradient(#fff5 1px,transparent 1.2px) 0 0 / 23px 23px;
  mask-image:linear-gradient(110deg,transparent 25%,black);
}
.cover-copy { position:relative; pointer-events:none; }
.cover-copy a { pointer-events:auto; display:inline-flex; border:1px solid #ffffff70; border-radius:40px; padding:14px 24px; background:#083d9a70; }
.cover-copy { padding-block: 64px; }
.cover-copy p { color: #e0f3ff; letter-spacing: .13em; }
.cover h1 { margin-block: 18px 30px; font-size: clamp(3rem, 6.35vw, 7rem); line-height: 1.06; }
.cover h1 em { color: #c9eeff; font-style: normal; }
.tour { text-decoration: underline; text-underline-offset: 5px; }
.street { isolation: isolate; scroll-margin-top: var(--head); }
.backdrop { display: none; }
.itinerary {
  position: sticky; top: var(--head); z-index: 2; display: flex; flex-wrap: wrap;
  justify-content: center; gap: 4px; padding: 8px; background: #061c36f5;
}
.itinerary a { padding: 9px 14px; color: #d7eaff; border-radius: 20px; font-size: .9rem; }
.itinerary a[aria-current] { color: #073773; background: white; }
.scene {
  display: grid; align-items: center; min-height: calc(100svh - var(--head));
  padding: 7vh max(5vw, (100% - 1280px) / 2); scroll-margin-top: calc(var(--head) + 56px);
  background: var(--street-image) center / cover;
}
.scene:nth-child(odd) .scene-copy { justify-self: end; }
.scene-copy {
  width: min(100%, 490px); min-width: 0; color: #112541; background: #f8fbfff7;
  padding: clamp(20px, 3vw, 42px); box-shadow: 0 12px 50px #03132b25; border-top: 3px solid #89bcff;
}
.kicker { color: #1555b8; font-size: .85rem; letter-spacing: .1em; }
.scene h2 { margin-block: 12px 16px; font-size: clamp(1.8rem, 3vw, 3.25rem); }
.paper-links { display: flex; flex-wrap: wrap; gap: 8px 16px; margin: 20px 0; font-size: .9rem; }
.paper-links a { border-bottom: 1px solid #acc9ed; }
.tour { display: inline-block; margin: 12px; }
.scene-copy :deep(.estimate) { background: #eef5ff; padding: 14px 16px; }
@media (max-width: 700px) {
  .paper-city { --head: 63px; }
  .itinerary { display: grid; grid-template-columns: repeat(4, 1fr); }
  .itinerary a { padding: 7px 0; text-align: center; font-size: .8rem; }
  .scene { padding: 20svh 16px 28px; scroll-margin-top: calc(var(--head) + 84px); }
}
@media (prefers-reduced-motion: no-preference) {
  .interactive .backdrop {
    display: block; position: sticky; top: var(--head); z-index: -1;
    height: calc(100dvh - var(--head)); margin-bottom: calc(var(--head) - 100dvh); overflow: clip;
  }
  .backdrop img {
    position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover;
    object-position: var(--x) var(--y); transform-origin: var(--x) var(--y); transform: scale(var(--zoom));
  }
  .backdrop img + img { opacity: var(--mix, 0); }
  .interactive .scene { background: transparent; }
  .itinerary::after {
    content: ''; position: absolute; inset: auto 0 0; height: 3px;
    background: linear-gradient(90deg, #467bff, #8ceaff); transform-origin: left;
    transform: scaleX(var(--journey, 0));
  }
  .itinerary a { transition: background .2s, color .2s; }
  .cover a { transition:background .25s; }
  .cover a:hover { background:#083d9a; }
  .scene-copy.motion-entered { animation: page-open .65s var(--motion-ease) both; transform-origin:50% 0; }
  @keyframes page-open { from { opacity:.3; transform:perspective(1100px) rotateX(-22deg) translateY(20px); } }
}
@media(max-width:800px) {
  .cover { align-items:start; min-height:max(670px,calc(100svh - var(--head))); }
  .cover-copy { padding-block:clamp(38px,7svh,80px); }
  .cover-copy p { font-size:.8rem; }
  .cover h1 { font-size:clamp(2.7rem,11vw,4rem); margin-bottom:22px; }
}
</style>
