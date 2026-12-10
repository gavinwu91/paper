<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, save } from './api'
interface Entry {slot:string; title:string; body:string; category:string; image:string; published:boolean}
const slots = [['product-1','实物档案一'],['product-2','实物档案二'],['product-3','实物档案三'],['story','真实采购故事'],['cooperation','合作说明']]
const categories = [['facial-tissues','抽纸'],['toilet-roll','卷纸'],['jumbo-roll','大盘纸'],['hand-towels','擦手纸'],['napkins','餐巾纸'],['cocktail-napkins','小方巾'],['kitchen-towels','厨房纸']]
const records = ref<Entry[]>([])
const slot = ref('product-1')
const blank = (key:string):Entry=>({slot:key,title:'',body:'',category:'',image:'',published:false})
const item = ref<Entry>(blank(slot.value))
const ready = ref(false)
const busy = ref(false)
const feedback = ref('')
function select(){item.value = {...(records.value.find(e=>e.slot===slot.value) || blank(slot.value))}; feedback.value=''}
async function load(){
  try { records.value = await api<Entry[]>('site/guides'); select(); ready.value=true }
  catch { feedback.value='读取失败，请重试。' }
}
async function store(){
  busy.value=true
  try {
    await save('site/guides',item.value)
    records.value=records.value.filter(e=>e.slot!==slot.value).concat({...item.value})
    feedback.value=item.value.published?'已发布到官网手册。':'草稿已保存，官网不展示此条记录。'
  } catch { feedback.value='保存失败。发布前请核对标题、正文和实物档案的品类、照片路径。' }
  finally {busy.value=false}
}
onMounted(load)
</script>
<template><section><h2>现场采购手册</h2>
<form v-if="ready" @submit.prevent="store"><fieldset :disabled="busy"><label>内容位置<select v-model="slot" @change="select"><option v-for="[key,label] in slots" :key="key" :value="key">{{label}}</option></select></label>
<label>标题或真实型号<input v-model.trim="item.title" maxlength="70" :required="item.published"></label>
<template v-if="slot.startsWith('product-')"><label>产品品类<select v-model="item.category" :required="item.published"><option value="">选择品类</option><option v-for="[id,name] in categories" :key="id" :value="id">{{name}}</option></select></label><label>已放入官网的实拍图路径<input v-model.trim="item.image" placeholder="/images/product-photo.webp" :required="item.published"></label></template>
<label>{{slot.startsWith('product-')?'已核实的规格、装箱量和适配提示':slot==='story'?'原始问题、核对过程与实际结果':'已确认的样品、分送、税费或运费安排'}}<textarea v-model.trim="item.body" maxlength="1600" :required="item.published"></textarea></label>
<label><input type="checkbox" v-model="item.published"> 资料已核实，公开展示</label><button>保存此条资料</button></fieldset></form>
<button v-else @click="load">重新读取</button><p role="status">{{feedback}}</p></section></template>
