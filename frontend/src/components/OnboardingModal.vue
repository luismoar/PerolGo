<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  open: boolean
  canInstallPrompt: boolean
}>()

const emit = defineEmits<{
  close: []
  install: []
}>()

const isStandalone = computed(() => {
  if (typeof window === 'undefined') return false
  const nav = window.navigator as Navigator & { standalone?: boolean }
  return window.matchMedia('(display-mode: standalone)').matches || nav.standalone === true
})

const isIos = computed(() => {
  if (typeof window === 'undefined') return false
  const ua = window.navigator.userAgent
  return /iPhone|iPad|iPod/i.test(ua)
})
</script>

<template>
  <div v-if="open" class="modal-backdrop" @click.self="emit('close')">
    <div class="modal-panel onboarding-panel" role="dialog" aria-modal="true" aria-label="Primeros pasos en PerolGo">
      <div class="onboarding-head">
        <span class="brand-mark" aria-hidden="true">P</span>
        <div>
          <h3>¡Bienvenido a PerolGo!</h3>
          <p class="onboarding-sub">Listas compartidas y cuentas claras. Sin registros.</p>
        </div>
      </div>

      <ol class="onboarding-steps">
        <li>
          <span class="onboarding-num">1</span>
          <div>
            <strong>Crea un evento o entra con código</strong>
            <p>Solo ves los eventos cuyo código guardas en este navegador.</p>
          </div>
        </li>
        <li>
          <span class="onboarding-num accent">2</span>
          <div>
            <strong>Anota la compra</strong>
            <p>Pulsa varios checkboxes para meter un ticket conjunto y elige si participan todos o solo algunos.</p>
          </div>
        </li>
        <li>
          <span class="onboarding-num">3</span>
          <div>
            <strong>Cuadra y salda</strong>
            <p>Calculamos el mínimo número de pagos. Toca a una persona para ver su desglose y pulsa <em>Saldar</em>.</p>
          </div>
        </li>
      </ol>

      <div v-if="!isStandalone" class="pwa-tip">
        <div class="pwa-tip-text">
          <strong>Llévala como una app</strong>
          <p v-if="isIos">
            En Safari, pulsa <strong>Compartir</strong> (↑) y elige <strong>Añadir a pantalla de inicio</strong>.
          </p>
          <p v-else-if="canInstallPrompt">
            Añade PerolGo a tu pantalla de inicio para abrirla a pantalla completa.
          </p>
          <p v-else>
            Desde el menú de tu navegador, elige <strong>Añadir a pantalla de inicio</strong>.
          </p>
        </div>
        <button
          v-if="props.canInstallPrompt && !isIos"
          type="button"
          class="btn btn-secondary btn-sm"
          @click="emit('install')"
        >
          Instalar
        </button>
      </div>

      <div class="onboarding-actions">
        <button type="button" class="btn btn-primary" @click="emit('close')">
          Empezar
        </button>
        <a
          href="/perolgo-explicativo.mp4"
          target="_blank"
          rel="noopener"
          class="btn btn-ghost btn-sm onboarding-video-link"
        >
          Ver vídeo explicativo
        </a>
      </div>
    </div>
  </div>
</template>
