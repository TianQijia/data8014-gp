<script setup>
import logo from '../../assets/hku-logo.png'
import stringRule from '../../assets/string-rule.png'
import originalMap from '../../assets/transformer-study-map.svg'
defineProps({ name: String, alt: String })
const images = { 'hku-logo.png': logo, 'string-rule.png': stringRule, 'transformer-study-map.svg': originalMap }
</script>
<template><img class="obj art" :src="images[name]" :alt="alt" /></template>
