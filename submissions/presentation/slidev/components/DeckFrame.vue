<script setup>
import { computed } from 'vue'
import { useNav } from '@slidev/client'
const props = defineProps({ section: String, page: Number, title: String, caption: String, source: String })
const { total } = useNav()
const sections = computed(() => ['COVER', 'CONTENTS', 'PRIOR', 'SETUP', 'RESULTS', 'DISCUSSION', props.section === 'APPENDIX' ? 'APPENDIX' : 'REFERENCES'])
</script>
<template>
  <div class="frame-nav"><span v-for="item in sections" :key="item" :class="{ active: item === section }">{{ item }}</span></div>
  <div class="frame-page">{{ String(page).padStart(2, '0') }} / {{ total }}</div>
  <div class="frame-rule top-rule"></div>
  <h1 v-if="title" class="frame-title">{{ title }}</h1>
  <div class="frame-rule bottom-rule"></div>
  <a v-if="source" class="frame-caption" :href="source">{{ caption }}</a>
  <div v-else class="frame-caption">{{ caption }}</div>
</template>
