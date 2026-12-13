<script setup>
import { ArrowRight, ExternalLink, Globe2 } from 'lucide-vue-next'

defineEmits(['inquire'])

const retailers = [
  { name: 'LuLu Hypermarket', detail: '在马斯喀特等地设有大型综合超市。', url: 'https://www.luluretail.com/media/news/lulu-expands-its-presence-in-oman-opens-new-hypermarket-in-al-qurum-muscat/' },
  { name: 'HyperMax', detail: 'Majid Al Futtaim 旗下零售品牌，在阿曼设有门店。', url: 'https://www.majidalfuttaim.com/en/what-we-do/our-industries/industry/retail' },
  { name: 'Nesto Hypermarket', detail: '在阿曼等海湾市场经营的连锁商超。', url: 'https://nestogroup.com/' },
]
</script>

<template>
  <section id="gulf" class="section gulf" aria-labelledby="gulf-title">
    <div class="wrap gulf-layout">
      <div class="gulf-intro">
        <p class="eyebrow"><Globe2 :size="18" aria-hidden="true" /> 海湾市场 · 阿曼</p>
        <h2 id="gulf-title">从北京看向海湾</h2>
        <p>我们关注阿曼大型商超的用纸需求。从货架上的抽纸、卷纸，到门店公区的大盘纸、擦手纸，两类采购有不同的规格和包装要求。</p>
        <p>欢迎海湾地区的零售商和经销商洽询。请注明目的地、采购量、标签语言及箱规要求，便于沟通供货条件。</p>
        <a class="button primary" href="#inquiry" @click="$emit('inquire')">咨询海湾采购 <ArrowRight :size="18" /></a>
      </div>
      <div class="gulf-retail">
        <h3>阿曼零售渠道举例</h3>
        <ul>
          <li v-for="retailer in retailers" :key="retailer.name">
            <a :href="retailer.url" target="_blank" rel="noopener noreferrer"><strong>{{ retailer.name }}</strong><ExternalLink :size="15" aria-hidden="true" /></a>
            <p>{{ retailer.detail }}</p>
          </li>
        </ul>
      </div>
    </div>
  </section>
</template>

<style scoped>
.gulf { background: linear-gradient(130deg, #eef6ff, #fff 68%); }
.gulf-layout { display: grid; grid-template-columns: 1.1fr 1fr; gap: clamp(24px, 7vw, 104px); align-items: center; }
.gulf-intro .eyebrow { display: flex; align-items: center; gap: 8px; }
.gulf-intro h2 { margin-bottom: 18px; }
.gulf-intro > p:not(.eyebrow) { margin-bottom: 12px; }
.gulf-intro .button { margin-top: 10px; }
.gulf-retail { padding: clamp(18px, 4vw, 44px); border: 1px solid var(--line); border-radius: 16px; background: #fff; }
.gulf-retail ul { list-style: none; padding: 0; margin: 16px 0 0; }
.gulf-retail li { border-top: 1px solid var(--line); padding: 13px 0; }
.gulf-retail li:last-child { padding-bottom: 0; }
.gulf-retail a { display: inline-flex; align-items: center; gap: 8px; color: #1246a2; }
.gulf-retail a:hover { text-decoration: underline; }
.gulf-retail p { margin-top: 4px; }
@media (max-width: 700px) { .gulf-layout { grid-template-columns: 1fr; } }
</style>
