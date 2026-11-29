<script setup>
defineProps({ section: String, page: Number, title: String, caption: String, source: String })
const sections = ['COVER', 'CONTENTS', 'PRIOR', 'SETUP', 'RESULTS', 'DISCUSSION', 'REFERENCES']
</script>
<template>
  <div class="frame-nav"><span v-for="item in sections" :key="item" :class="{ active: item === section }">{{ item }}</span></div>
  <div class="frame-page">{{ String(page).padStart(2, '0') }} / 13</div>
  <div class="frame-rule top-rule"></div>
  <h1 v-if="title" class="frame-title">{{ title }}</h1>
  <div class="frame-rule bottom-rule"></div>
  <a v-if="source" class="frame-caption" :href="source">{{ caption }}</a>
  <div v-else class="frame-caption">{{ caption }}</div>
  <svg width="0" height="0" class="frame-defs"><defs><marker :id="`arrow-${page}`" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#10172B" /></marker></defs></svg>
</template>
