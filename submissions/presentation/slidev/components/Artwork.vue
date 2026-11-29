<script setup>
import logo from '../../assets/hku-logo.png'
import stringRule from '../../assets/string-rule.png'
import stateAccess from '../../assets/state-access.png'
import registerBank from '../../assets/register-bank.png'
import transformerMap from '../../assets/transformer-study-map.svg'
defineProps({ name: String, alt: String })
const images = { 'hku-logo.png': logo, 'string-rule.png': stringRule, 'state-access.png': stateAccess, 'register-bank.png': registerBank, 'transformer-study-map.svg': transformerMap }
</script>
<template><img class="obj art" :src="images[name]" :alt="alt" /></template>
