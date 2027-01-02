<script setup lang="ts">
import { computed } from 'vue'

defineProps<{
  open: boolean
}>()

const emit = defineEmits<{
  close: []
}>()

const isIos = computed(() => {
  if (typeof window === 'undefined') return false
  return /iPhone|iPad|iPod/i.test(window.navigator.userAgent)
})
</script>

<template>
  <div v-if="open" class="modal-backdrop" @click.self="emit('close')">
    <div
      class="modal-panel onboarding-panel"
      role="dialog"
      aria-modal="true"
      aria-label="Cómo añadir PerolGo a tu pantalla de inicio"
    >
      <div class="onboarding-head">
        <img src="/icon.svg" alt="" class="brand-mark" />
        <div>
          <h3>Añadir a pantalla de inicio</h3>
          <p class="onboarding-sub">Ábrela como una app a pantalla completa.</p>
        </div>
      </div>

      <ol v-if="isIos" class="onboarding-steps">
        <li>
          <span class="onboarding-num">1</span>
          <div>
            <strong>Pulsa el botón Compartir (↑)</strong>
            <p>Lo encontrarás en la barra inferior de Safari.</p>
          </div>
        </li>
        <li>
          <span class="onboarding-num accent">2</span>
          <div>
            <strong>Elige «Añadir a pantalla de inicio»</strong>
            <p>Desliza el menú hacia abajo si no aparece a la primera y confirma con <strong>Añadir</strong>.</p>
          </div>
        </li>
      </ol>

      <ol v-else class="onboarding-steps">
        <li>
          <span class="onboarding-num">1</span>
          <div>
            <strong>Abre el menú del navegador</strong>
            <p>Pulsa el icono de los tres puntos (⋮ o ⋯) en tu navegador.</p>
          </div>
        </li>
        <li>
          <span class="onboarding-num accent">2</span>
          <div>
            <strong>Pulsa «Añadir a pantalla de inicio»</strong>
            <p>O «Instalar aplicación», según tu navegador, y confirma.</p>
          </div>
        </li>
      </ol>

      <div class="onboarding-actions">
        <button type="button" class="btn btn-primary" @click="emit('close')">
          Entendido
        </button>
      </div>
    </div>
  </div>
</template>
