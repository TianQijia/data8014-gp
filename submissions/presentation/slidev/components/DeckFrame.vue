<script setup>
import { useNav } from '@slidev/client'
defineProps({ section: String, page: Number, title: String, sources: Array, caption: String, hideTitle: Boolean })
const { total } = useNav()
const sections = ['Background & setup', 'Results', 'Discussion', 'References', 'Appendix']
</script>
<template>
  <template v-if="page > 1">
    <div v-for="(item, index) in sections" :key="item" class="obj text" :style="{ left: `${115 + 146 * index}px`, top: '19px', width: '146px', height: '10.91px', textAlign: 'center', fontSize: '9px', fontWeight: item === section ? 700 : 400, color: item === section ? '#E0522D' : '#696C70' }">{{ item }}</div>
    <div class="obj text" style="left:850px;top:18px;width:90px;height:13.33px;font-size:11px;font-weight:700;">{{ String(page).padStart(2, '0') }} / {{ total }}</div>
    <div class="obj shape" style="left:36px;top:42.5px;width:888px;height:1px;background:#10172B;border:0;"></div>
  </template>
  <div v-if="title && !hideTitle" class="obj text" style="left:40px;top:58px;width:880px;height:33.93px;font-family:Georgia,sans-serif;font-size:28px;font-weight:700;">{{ title }}</div>
  <div class="obj shape" style="left:40px;top:488.5px;width:880px;height:1px;background:#C1C8CD;border:0;"></div>
  <div v-if="caption" class="frame-caption">{{ caption }}</div>
  <template v-else><a v-for="(source, index) in sources" :key="source.url" class="obj text" :href="source.url" :style="{ left: `${40 + 210 * index}px`, top: '497px', width: '205px', height: '9.69px', fontSize: '8px', color: '#465A82' }">{{ source.label }}</a></template>
</template>
